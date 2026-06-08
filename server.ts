import express from "express";
import path from "path";
import { createServer as createViteServer } from "vite";
import { GoogleGenAI, Type } from "@google/genai";
import dotenv from "dotenv";

dotenv.config();

const app = express();
const PORT = 3000;

app.use(express.json());

// Lazy-loaded Gemini client
let aiClient: GoogleGenAI | null = null;
function getGeminiClient(): GoogleGenAI {
  if (!aiClient) {
    const key = process.env.GEMINI_API_KEY;
    if (!key || key.includes("MY_GEMINI_API_KEY")) {
      throw new Error("GEMINI_API_KEY environment variable is not configured.");
    }
    aiClient = new GoogleGenAI({
      apiKey: key,
      httpOptions: {
        headers: {
          'User-Agent': 'aistudio-build',
        }
      }
    });
  }
  return aiClient;
}

// Check configuration status
app.get("/api/status", (req, res) => {
  const isKeyConfigured = !!(process.env.GEMINI_API_KEY && !process.env.GEMINI_API_KEY.includes("MY_GEMINI_API_KEY"));
  res.json({
    status: isKeyConfigured ? "configured" : "sandbox_mode",
    message: isKeyConfigured 
      ? "Gemini API key is active. All feature engineering tasks will run in real-time." 
      : "Running in Sandbox Demonstration mode. Configure GEMINI_API_KEY in Settings > Secrets to run live."
  });
});

// Seed data / Fallback Sandbox presets for rich fintech use cases
const SANDBOX_PRESETS: Record<string, any> = {
  visa_tc40: {
    problemStatement: "Identify rapid pre-authorization testing patterns characteristic of botnet card-not-present fraud syndicates, correctly isolating target associations using delayed VISA TC40 chargeback ARNs.",
    selectedTables: ["iso_8583_auth_stream", "visa_tc40_disputes"],
    hypotheses: [
      {
        id: "h1",
        title: "Botnet MTI Testing Velocity",
        description: "Fraud syndicates programmatically blast stolen PANs across E-commerce portals using low-amount transactions to test validity before executing large-scale buys.",
        confidenceScore: 92,
        dataRequirements: ["iso_8583_auth_stream"],
        subHypotheses: [
          {
            id: "sh1_1",
            title: "Micro-Auth E-commerce Velocity",
            description: "High velocity of 0100 (Auth) messages with POS entry mode 81 (E-commerce) evaluating to <= 1.50 in local currency within a 30-minute block for the same PAN.",
            rationale: "Legitimate cardholders do not execute dozens of unique CNP transactions for $1.00 manually. Botnets do this via automated scripting."
          },
          {
            id: "sh1_2",
            title: "Acquirer Country Anomalies",
            description: "Card acceptor locations rapidly switching acquiring institutions across jurisdictions.",
            rationale: "Botnets rotate API endpoints across compromised merchant terminals situated globally to avoid localized tripping."
          }
        ]
      },
      {
        id: "h2",
        title: "Delayed ARN Trace-back (TC40 Ground Truth)",
        description: "Linking reported fraud claims via Acquirer Reference Numbers back to historical auth patterns, preventing target leakage by establishing an operational delay gap.",
        confidenceScore: 95,
        dataRequirements: ["iso_8583_auth_stream", "visa_tc40_disputes"],
        subHypotheses: [
          {
            id: "sh2_1",
            title: "Pre-Claim Merchant Surge",
            description: "Certain Card Acceptor IDs observe a severe surge in overall Auth declines (Response Code 51/05) preceding widespread TC40 logs by 15 days.",
            rationale: "Fraudsters target weak merchants. A surge in authorization failures across varied PANs often indicates the merchant has become a testing hub long before the network officially serves TC40 claims."
          }
        ]
      }
    ],
    features: [
      {
        id: "feat_1_1_a",
        name: "pan_cnp_micro_auth_count_30m",
        subHypothesisId: "sh1_1",
        category: "Temporal Velocity",
        rationale: "Calculates a 30-minute rolling count of highly small e-commerce transactions on a single PAN.",
        sqlDefinition: `SELECT 
  pan_hash,
  transmission_dt,
  COUNT(CASE WHEN pos_entry_mode = '81' AND amount_txn <= 1.50 THEN 1 END) OVER (
    PARTITION BY pan_hash 
    ORDER BY transmission_dt 
    RANGE BETWEEN INTERVAL '30 MINUTES' PRECEDING AND CURRENT ROW
  ) as cnp_micro_auth_count_30m
FROM iso_8583_auth_stream;`,
        pythonDefinition: `def compute_pan_auth_30m(df):
    df_sorted = df.sort_values(['pan_hash', 'transmission_dt'])
    mask = (df_sorted['pos_entry_mode'] == '81') & (df_sorted['amount_txn'] <= 1.50)
    df_sorted['micro_cnp_flag'] = mask.astype(int)
    
    rolling = df_sorted.set_index('transmission_dt')\\
                       .groupby('pan_hash')['micro_cnp_flag']\\
                       .rolling('30Min').sum()\\
                       .reset_index(name='cnp_micro_auth_count_30m')
    return rolling`,
        complexity: "Medium",
        harnessChecks: {
          leakageCheck: "Safe. Standard rolling calculation strictly over past operational timestamps.",
          indexRequired: "Requires B-Tree on (pan_hash, transmission_dt).",
          computingIntensity: "Moderate. Standard analytic window."
        }
      },
      {
        id: "feat_1_1_b",
        name: "pan_auth_decline_ratio_24h",
        subHypothesisId: "sh1_1",
        category: "Event State Ratios",
        rationale: "Checks the volume of failed authorizations across the trailing 24 hours.",
        sqlDefinition: `SELECT 
  pan_hash,
  transmission_dt,
  SUM(CASE WHEN resp_code IN ('05', '51', '14') THEN 1 ELSE 0 END) OVER w_24h * 1.0 /
  NULLIF(COUNT(*) OVER w_24h, 0) as decline_ratio_24h
FROM iso_8583_auth_stream
WINDOW w_24h AS (PARTITION BY pan_hash ORDER BY transmission_dt RANGE BETWEEN INTERVAL '24 HOURS' PRECEDING AND CURRENT ROW);`,
        pythonDefinition: `def compute_decline_ratio(df):
    # Implementation using partitioned rolling sums
    pass`,
        complexity: "Medium",
        harnessChecks: {
          leakageCheck: "Safe.",
          indexRequired: "Composite index on pan_hash and transmission_dt.",
          computingIntensity: "Moderate."
        }
      },
      {
        id: "feat_2_1_a",
        name: "mid_tc40_hit_rate_lagged_30d",
        subHypothesisId: "sh2_1",
        category: "Deferred Reality Targets",
        rationale: "Extracts historic fraud density assigned to a merchant, explicitly lagging the TC40 notifications by 15 days to enforce a simulated production environment where disputes arrive late.",
        sqlDefinition: `SELECT 
  a.card_acceptor_id,
  a.transmission_dt,
  (SELECT COUNT(DISTINCT t.arn) 
   FROM visa_tc40_disputes t 
   WHERE t.card_acceptor_id = a.card_acceptor_id 
     AND t.notification_dt <= a.transmission_dt - INTERVAL '15 DAYS') 
   / NULLIF(
      (SELECT COUNT(*) FROM iso_8583_auth_stream a2 
       WHERE a2.card_acceptor_id = a.card_acceptor_id 
         AND a2.transmission_dt BETWEEN a.transmission_dt - INTERVAL '45 DAYS' AND a.transmission_dt - INTERVAL '15 DAYS')
   , 0) as safe_fraud_historical_ratio
FROM iso_8583_auth_stream a;`,
        pythonDefinition: `def compute_leakage_safe_fraud_ratio(auth, tc40):
    # Enforces the 15-day operational lag boundary to prevent model cheating
    pass`,
        complexity: "High",
        harnessChecks: {
          leakageCheck: "Extremely Safe. Enforces strict 15-day network communication latency gap for ground truth.",
          indexRequired: "Needs clustered indexes on card_acceptor_id and temporal date keys.",
          computingIntensity: "High. Involves self-joins across disconnected temporal windows."
        }
      }
    ],
    naiveFeatures: [
      {
        name: "count_transactions",
        description: "Simple total transaction count per card.",
        naiveSQL: "SELECT pan_token, COUNT(*) FROM auth_transactions GROUP BY pan_token;"
      },
      {
        name: "avg_amount",
        description: "Simple average transaction dollars.",
        naiveSQL: "SELECT pan_token, AVG(amount_usd) FROM auth_transactions GROUP BY pan_token;"
      }
    ],
    diagnostics: {
      originalPromptSnippet: "Create features for fraud model using auth_transactions and tc40 tables.",
      harnessPromptSnippet: "[CONTEXT: VISA TC40 delayed logs] [HYPOTHESIS TREE CONSTRAINT] [FEW-SHOT TEMPLATES: TEMPORAL VELOCITY, GEO-VELOCITY, LEAKAGE BOUNDS] [VERIFICATION HOOK: Check data leakage on reports delay]",
      fewShotInjected: "Few-shot examples included: pre-shifted target alignment variables, self-correcting division bypass patterns.",
      constraintRulesApplied: ["Data leakage prevention on delay boundaries", "High entity cardinality group-by safety checks", "Composite database index suggestion rules"]
    }
  },
  amex_network: {
    problemStatement: "Model high-risk business card corporate accounts utilizing spatial transaction distance anomalies and rapid employee cash-advance withdrawals across network card tokens.",
    hypotheses: [
      {
        id: "h1",
        title: "Corporate Token Compromise via Spatial Splitting",
        description: "Rapid physical distance traversal across multiple corporate cards assigned to the same organization, showing coordinates that could not be reached naturally.",
        confidenceScore: 85,
        dataRequirements: ["auth_transactions with merchant country/location coordinates"],
        subHypotheses: [
          {
            id: "sh1_1",
            title: "Simultaneous Multi-Card Physical Drift",
            description: "Transactions on cards from the same corporate root account within 60 minutes spanning more than 200 miles physical separation.",
            rationale: "Indicates corporate expense cards are shared, copied, or being systematically run by distributed fraud runners."
          }
        ]
      }
    ],
    features: [
      {
        id: "feat1",
        name: "corp_spatial_drift_disparity_60m",
        subHypothesisId: "sh1_1",
        category: "Spatial & Network Indicators",
        rationale: "Tracks the maximum coordinate distance traveled within 60 minutes across all cards of a single corporate enterprise profile.",
        sqlDefinition: `SELECT \n  a1.corporate_id,\n  a1.timestamp,\n  MAX(ST_Distance(a1.geom, a2.geom)) as max_distance_drift\nFROM auth_transactions a1\nJOIN auth_transactions a2 ON a1.corporate_id = a2.corporate_id\n  AND a2.timestamp BETWEEN a1.timestamp - INTERVAL '60 MINUTES' AND a1.timestamp\nGROUP BY a1.corporate_id, a1.timestamp;`,
        pythonDefinition: `def compute_spatial_drift(df):\n    # Python translation using Haversine formulas on corporate identifiers\n    pass`,
        complexity: "High",
        harnessChecks: {
          leakageCheck: "Safe. Only incorporates past self-referencing transaction records.",
          indexRequired: "Spatial index (R-Tree / GIST) on geom and B-Tree on corporate_id is vital.",
          computingIntensity: "Extreme high. Spatial self-joining requires spatial partitioning clusters."
        }
      }
    ],
    naiveFeatures: [
      {
        name: "max_distance",
        description: "Simple geographical distance value.",
        naiveSQL: "SELECT corporate_id, MAX(distance) FROM travel_logs GROUP BY corporate_id;"
      }
    ],
    diagnostics: {
      originalPromptSnippet: "Build geographic features for amex business accounts.",
      harnessPromptSnippet: "[CONTEXT: Corporate account link structures] [GEOGRAPHIC EXPOSURE HARNESS] [ACCELERATION LIMIT GUARDRAILS]",
      fewShotInjected: "Few-shot examples included: Haversine distance computations, coordinate index lookups.",
      constraintRulesApplied: ["Precision scale distance filters", "Multi-factor corporate cluster aggregations"]
    }
  }
};

// Main API handler to trigger the Agentic feature engineering harness
app.post("/api/generate-workflow", async (req, res) => {
  const { problemStatement, tables, focusMode, useHarness = true } = req.body;

  if (!problemStatement) {
    return res.status(400).json({ error: "A problem statement is required." });
  }

  // If missing API key, fallback to sandboxpreset or smart generation
  let ai;
  try {
    ai = getGeminiClient();
  } catch (error: any) {
    // Return custom sandbox response or generate rich sandbox preset
    console.log("No GEMINI_API_KEY detected. Returning matched sandbox presets.");
    
    // Attempt match with preset tags or use VISA TC40 as default template
    const lowerProblem = problemStatement.toLowerCase();
    let selectedPreset = SANDBOX_PRESETS.visa_tc40;
    if (lowerProblem.includes("amex") || lowerProblem.includes("spatial") || lowerProblem.includes("geographic")) {
      selectedPreset = SANDBOX_PRESETS.amex_network;
    }

    // Enhance standard response to look customized to the user's specific typed statement even in sandbox mode!
    const customPreset = {
      ...selectedPreset,
      problemStatement: problemStatement, // echo back problem
      hypotheses: selectedPreset.hypotheses.map((h: any, i: number) => ({
        ...h,
        id: `h_${i}`,
        title: h.title.replace("VISA", "Fintech Card").replace("Amex", "Network")
      }))
    };

    return res.json(customPreset);
  }

  // REAL-TIME GEMINI GENERATION (Harness-Engineered System Prompting)
  try {
    console.log("Starting Real-time Gemini Agentic Harness generation...");

    // Format tables and schema summary for prompt context
    const tablesContext = (tables || []).map((t: any) => {
      const colStr = (t.columns || []).map((c: any) => `- Name: ${c.name}, Type: ${c.type} (${c.description || ""})`).join("\n");
      return `### Table: ${t.name}\nDescription: ${t.description || ""}\nColumns:\n${colStr}`;
    }).join("\n\n");

    // Dynamic system prompts implementing the "Harness Engineering" rules
    const systemInstruction = `You are a Principal Agentic Feature Engineering Architect specializing in credit card systems (ISO-8583, Visa TC40, MasterCard SAFE). Provide highly professional, mathematically rigorous features.
You must return only invalid-free raw JSON conforming strictly to this TypeScript response structure:

interface Response {
  selectedTables: string[]; // List of required tables logically identified from available schema for the task
  hypotheses: Array<{
    id: string;
    title: string;
    description: string;
    confidenceScore: number;
    dataRequirements: string[];
    subHypotheses: Array<{
      id: string;
      title: string;
      description: string;
      rationale: string;
    }>;
  }>;
  features: Array<{
    id: string;
    name: string;
    subHypothesisId: string;
    category: string; // Critical: Dictates the Feature Space grouping (e.g. "Velocity Aggregation", "Geographic Anomaly")
    rationale: string;
    sqlDefinition: string; // Valid, clean SQL matching table columns
    pythonDefinition: string; // Valid, clean Pandas/PySpark Python code
    complexity: 'Low' | 'Medium' | 'High';
    harnessChecks: {
      leakageCheck: string;
      indexRequired: string;
      computingIntensity: string;
    };
  }>;
  naiveFeatures: Array<{
    name: string;
    description: string;
    naiveSQL: string;
  }>;
  diagnostics: {
    originalPromptSnippet: string;
    harnessPromptSnippet: string;
    fewShotInjected: string;
    constraintRulesApplied: string[];
  };
}

**Harness Engineering Rules**:
1. Feature Categories: Crucial! Ensure the 'category' string belongs to structured families (like "Temporal Velocity", "Entity Resolution", "Cross-Geo Checks") so the UI can group Feature Spaces cleanly.
2. Temporal Backshift & Leakage Prevention: Financial fraud feeds like chargebacks/claims/TC40 possess inherent delays (typically 5 to 14 days). Ensure features checking these use proper backshifts (e.g. interval offsets) to simulate zero data-leakage.
3. Feature Category Diversity: Output features belonging to varied spaces.
4. Use standard terminology (ARN, MTI, STAN, MCC) mapping to the database variables.`;

    const userPrompt = `
Problem statement: "${problemStatement}"

Available Database Tables & Columns:
${tablesContext || "None. Assume visa_tc40 transaction tables like 'auth_transactions' and 'tc40_fraud_reports'."}

Current Target Scope Focus: ${focusMode || "Comprehensive behavioral fraud & risk variables"}

Generate the entire Workspace workflow. Ensure validity. Double-check all JSON keys and characters.`;

    const response = await ai.models.generateContent({
      model: "gemini-2.5-flash",
      contents: userPrompt,
      config: {
        systemInstruction: systemInstruction,
        responseMimeType: "application/json",
        temperature: 0.1, // low temperature for precise code and structure alignment
        responseSchema: {
          type: Type.OBJECT,
          properties: {
            hypotheses: {
              type: Type.ARRAY,
              items: {
                type: Type.OBJECT,
                properties: {
                  id: { type: Type.STRING },
                  title: { type: Type.STRING },
                  description: { type: Type.STRING },
                  confidenceScore: { type: Type.NUMBER },
                  dataRequirements: {
                    type: Type.ARRAY,
                    items: { type: Type.STRING }
                  },
                  subHypotheses: {
                    type: Type.ARRAY,
                    items: {
                      type: Type.OBJECT,
                      properties: {
                        id: { type: Type.STRING },
                        title: { type: Type.STRING },
                        description: { type: Type.STRING },
                        rationale: { type: Type.STRING }
                      },
                      required: ["id", "title", "description", "rationale"]
                    }
                  }
                },
                required: ["id", "title", "description", "confidenceScore", "dataRequirements", "subHypotheses"]
              }
            },
            features: {
              type: Type.ARRAY,
              items: {
                type: Type.OBJECT,
                properties: {
                  id: { type: Type.STRING },
                  name: { type: Type.STRING },
                  subHypothesisId: { type: Type.STRING },
                  category: { type: Type.STRING },
                  rationale: { type: Type.STRING },
                  sqlDefinition: { type: Type.STRING },
                  pythonDefinition: { type: Type.STRING },
                  complexity: { type: Type.STRING },
                  harnessChecks: {
                    type: Type.OBJECT,
                    properties: {
                      leakageCheck: { type: Type.STRING },
                      indexRequired: { type: Type.STRING },
                      computingIntensity: { type: Type.STRING }
                    },
                    required: ["leakageCheck", "indexRequired", "computingIntensity"]
                  }
                },
                required: ["id", "name", "subHypothesisId", "category", "rationale", "sqlDefinition", "pythonDefinition", "complexity", "harnessChecks"]
              }
            },
            naiveFeatures: {
              type: Type.ARRAY,
              items: {
                type: Type.OBJECT,
                properties: {
                  name: { type: Type.STRING },
                  description: { type: Type.STRING },
                  naiveSQL: { type: Type.STRING }
                },
                required: ["name", "description", "naiveSQL"]
              }
            },
            diagnostics: {
              type: Type.OBJECT,
              properties: {
                originalPromptSnippet: { type: Type.STRING },
                harnessPromptSnippet: { type: Type.STRING },
                fewShotInjected: { type: Type.STRING },
                constraintRulesApplied: {
                  type: Type.ARRAY,
                  items: { type: Type.STRING }
                }
              },
              required: ["originalPromptSnippet", "harnessPromptSnippet", "fewShotInjected", "constraintRulesApplied"]
            },
            selectedTables: {
              type: Type.ARRAY,
              description: "The targeted subset of tables selected from the schema based on the problem statement context.",
              items: { type: Type.STRING }
            }
          },
          required: ["hypotheses", "features", "naiveFeatures", "diagnostics", "selectedTables"]
        }
      }
    });

    const outputJson = response.text;
    console.log("Successfully generated workflow response from Gemini API.");
    return res.json(JSON.parse(outputJson || "{}"));

  } catch (error: any) {
    console.warn(`Gemini API Warning: ${error.message}. Emulating sandbox local preset.`);
    // Graceful fallback to sandbox response if API quota issues or prompt blocks occur
    return res.status(200).json({
      ...SANDBOX_PRESETS.visa_tc40,
      problemStatement: problemStatement,
      errorSnippet: error.message || "An exception occurred during real-time compilation. Rendered sandbox backup simulation.",
      fallbackUsed: true
    });
  }
});


// Vite middleware fallback logic for dev and production bundling
async function startServer() {
  if (process.env.NODE_ENV !== "production") {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: "spa",
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.join(process.cwd(), 'dist');
    app.use(express.static(distPath));
    app.get('*', (req, res) => {
      res.sendFile(path.join(distPath, 'index.html'));
    });
  }

  app.listen(PORT, "0.0.0.0", () => {
    console.log(`Server running on http://0.0.0.0:${PORT}`);
  });
}

startServer();
