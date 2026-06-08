export interface ColumnMetadata {
  name: string;
  type: string;
  description: string;
}

export interface TableSummary {
  name: string;
  description: string;
  columns: ColumnMetadata[];
}

export interface SubHypothesis {
  id: string;
  title: string;
  description: string;
  rationale: string;
}

export interface Hypothesis {
  id: string;
  title: string;
  description: string;
  confidenceScore: number;
  dataRequirements: string[];
  subHypotheses: SubHypothesis[];
}

export interface FeatureDefinition {
  id: string;
  name: string;
  subHypothesisId: string;
  category: string; // e.g. "Velocity aggregate", "Entity profile status", "Cross-table linkage indicator"
  rationale: string;
  sqlDefinition: string;
  pythonDefinition: string;
  complexity: 'Low' | 'Medium' | 'High';
  harnessChecks: {
    leakageCheck: string;
    indexRequired: string;
    computingIntensity: string;
  };
}

export interface NaiveFeature {
  name: string;
  description: string;
  naiveSQL: string;
}

export interface ExecutionDiagnostic {
  originalPromptSnippet: string;
  harnessPromptSnippet: string;
  fewShotInjected: string;
  constraintRulesApplied: string[];
}

export interface FeatureEngineeringWorkflow {
  problemStatement: string;
  selectedTables: string[];
  hypotheses: Hypothesis[];
  features: FeatureDefinition[];
  naiveFeatures: NaiveFeature[];
  diagnostics: ExecutionDiagnostic;
}
