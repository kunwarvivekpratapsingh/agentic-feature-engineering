import { TableSummary } from "./types";

export const FINTECH_TABLE_PRESETS: TableSummary[] = [
  {
    name: "iso_8583_auth_stream",
    description: "Primary authorization stream based on ISO-8583 financial transaction card originated messages.",
    columns: [
      { name: "mti", type: "VARCHAR", description: "Message Type Indicator, e.g., 0100 for Auth Request." },
      { name: "pan_hash", type: "VARCHAR", description: "Primary Account Number (Tokenized)." },
      { name: "processing_code", type: "VARCHAR", description: "Transaction type and account type mapping." },
      { name: "amount_txn", type: "DECIMAL", description: "Transaction amount in local currency." },
      { name: "transmission_dt", type: "TIMESTAMP", description: "Transmission Date and Time (UTC)." },
      { name: "stan", type: "VARCHAR", description: "System Trace Audit Number. Unique per cycle." },
      { name: "mcc", type: "VARCHAR", description: "Merchant Category Code (e.g., 5411 Grocery)." },
      { name: "pos_entry_mode", type: "VARCHAR", description: "Point of Service Entry Mode (e.g., 05 Chip, 01 Manual, 81 E-commerce)." },
      { name: "acq_inst_id", type: "VARCHAR", description: "Acquiring Institution Identification Code." },
      { name: "arn", type: "VARCHAR", description: "Acquirer Reference Number - unique life-cycle identifier." },
      { name: "card_acceptor_id", type: "VARCHAR", description: "Merchant ID (MID)." },
      { name: "card_acceptor_loc", type: "VARCHAR", description: "Merchant Name, City, State, and Country." },
      { name: "resp_code", type: "VARCHAR", description: "Authorization Response Code (e.g., 00 Approved, 51 Insufficient Funds)." }
    ]
  },
  {
    name: "visa_tc40_disputes",
    description: "Visa TC40 / Mastercard SAFE fraud report data representing delayed settled claims.",
    columns: [
      { name: "tc40_record_type", type: "VARCHAR", description: "Standard TC40 record indicator." },
      { name: "pan_hash", type: "VARCHAR", description: "Tokenized card number." },
      { name: "arn", type: "VARCHAR", description: "Acquirer Reference Number. Serves as ground-truth join key to parent auth." },
      { name: "fraud_type_code", type: "VARCHAR", description: "Fraud Classification (e.g. 01: Stolen, 04: Counterfeit, 05: CNP)." },
      { name: "fraud_amount", type: "DECIMAL", description: "Settlement amount reported as fraudulent." },
      { name: "notification_dt", type: "TIMESTAMP", description: "Date the issuer confirmed the fraud claim with network (highly delayed)." }
    ]
  }
];

export const WORKSPACE_PRESETS = [
  {
    id: "visa_tc40_run",
    name: "Card-Not-Present Fraud Velocity",
    description: "Detect low-value card validity tests and delayed counterfeit claims",
    problemStatement: "Identify rapid pre-authorization testing patterns characteristic of botnet card-not-present fraud syndicates, correctly isolating target associations using delayed VISA TC40 chargeback ARNs."
  }
];
