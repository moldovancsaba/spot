import Foundation

// Rows, reports, batch operations and health checks, as the `checker` commands return them.

struct SpotRowSummary: Decodable, Identifiable {
    let batchID: String
    let rowNo: Int
    let position: Int
    let itemID: String
    let theirFlag: String
    let verdict: String
    let disputeType: String?
    let category: String?
    let support: String
    let quoteFound: Int?
    let excerpt: String
    let version: String?
    var id: String { "\(batchID)#\(rowNo)" }

    private enum CodingKeys: String, CodingKey {
        case position, verdict, category, support, excerpt, version
        case batchID = "batch_id"
        case rowNo = "row_no"
        case itemID = "item_id"
        case theirFlag = "their_flag"
        case disputeType = "dispute_type"
        case quoteFound = "quote_found"
    }
}

struct SpotRowsPage: Decodable {
    let jobID: String
    let view: String
    let total: Int
    let offset: Int
    let limit: Int
    let viewCounts: [String: Int]
    let theirOptions: [String]
    let versionOptions: [String]?
    let categoryOptions: [String]?
    let filterVersion: String?
    let filterCategory: String?
    let rows: [SpotRowSummary]

    private enum CodingKeys: String, CodingKey {
        case view, total, offset, limit, rows
        case jobID = "job_id"
        case viewCounts = "view_counts"
        case theirOptions = "their_options"
        case versionOptions = "version_options"
        case categoryOptions = "category_options"
        case filterVersion = "filter_version"
        case filterCategory = "filter_category"
    }
}

struct SpotRowAnswer: Decodable, Identifiable {
    let round: Int
    let resultID: String
    let verdict: String
    let disputeType: String?
    let category: String?
    let quote: String?
    let quoteFound: Int?
    let reason: String?
    let notes: [String]
    let support: String
    let supportEvidence: String
    let seconds: Double?
    let reused: Bool
    let model: String
    let modelDigest: String
    let promptVersion: String
    let checkedAt: Int
    var id: String { resultID }

    private enum CodingKeys: String, CodingKey {
        case round, verdict, category, quote, reason, notes, support, seconds, reused, model
        case resultID = "result_id"
        case disputeType = "dispute_type"
        case quoteFound = "quote_found"
        case supportEvidence = "support_evidence"
        case modelDigest = "model_digest"
        case promptVersion = "prompt_version"
        case checkedAt = "checked_at"
    }
}

struct SpotRowFailure: Decodable, Identifiable {
    let round: Int
    let status: String
    let attempts: Int
    let error: String
    var id: Int { round }
}

struct SpotRowDetail: Decodable {
    let batchID: String
    let batchName: String
    let rowNo: Int
    let itemID: String
    let text: String
    let theirRaw: String
    let theirFlag: String
    let deliveredFile: String?
    let testBasis: String
    let answers: [SpotRowAnswer]
    let failures: [SpotRowFailure]

    private enum CodingKeys: String, CodingKey {
        case text, answers, failures
        case batchID = "batch_id"
        case batchName = "batch_name"
        case rowNo = "row_no"
        case itemID = "item_id"
        case theirRaw = "their_raw"
        case theirFlag = "their_flag"
        case deliveredFile = "delivered_file"
        case testBasis = "test_basis"
    }
}

struct SpotFlagLine: Decodable, Identifiable {
    let theirFlag: String
    let rows: Int
    let verdicts: [String: Int]
    let spotCategories: [String: Int]
    var id: String { theirFlag }

    private enum CodingKeys: String, CodingKey {
        case rows, verdicts
        case theirFlag = "their_flag"
        case spotCategories = "spot_categories"
    }
}

struct SpotTestFigure: Decodable, Identifiable {
    let group: String
    let name: String
    let agreed: Int
    let cases: Int
    let level: String
    var id: String { group + name }
}

struct SpotTestReport: Decodable {
    let basis: String
    let evidence: String
    let figures: [SpotTestFigure]
    let tested: Bool
    let promptVersion: String

    private enum CodingKeys: String, CodingKey {
        case basis, evidence, figures, tested
        case promptVersion = "prompt_version"
    }
}

struct SpotResultFile: Decodable, Identifiable {
    let batchID: String
    let name: String
    let first: Int
    let round: Int
    let path: String
    let delivered: Bool
    let checksFailed: [String]
    let at: Int
    let reasons: [String]?
    let hold: String?
    var id: String { path }

    private enum CodingKeys: String, CodingKey {
        case name, first, round, path, delivered, at, reasons, hold
        case batchID = "batch_id"
        case checksFailed = "checks_failed"
    }
}

struct SpotJobReport: Decodable {
    let jobID: String
    let name: String
    let processed: Int
    let counts: SpotCounts
    let byTheirFlag: [SpotFlagLine]
    let test: SpotTestReport
    let files: [SpotResultFile]
    let liveVersion: String?
    let liveRows: Int?
    let olderRows: Int?
    let filterVersion: String?
    let filterCategory: String?
    let versionOptions: [String]?
    let categoryOptions: [String]?

    private enum CodingKeys: String, CodingKey {
        case name, processed, counts, test, files
        case liveVersion = "live_version"
        case liveRows = "live_rows"
        case olderRows = "older_rows"
        case filterVersion = "filter_version"
        case filterCategory = "filter_category"
        case versionOptions = "version_options"
        case categoryOptions = "category_options"
        case jobID = "job_id"
        case byTheirFlag = "by_their_flag"
    }
}

struct SpotCheck: Decodable, Identifiable {
    let name: String
    let status: String
    let detail: String
    let label: String?
    var id: String { name }
}

struct SpotRoundEvent: Decodable {
    let at: Int
    let kind: String
    let detail: String
}

struct SpotRound: Decodable, Identifiable {
    let round: Int
    let roundID: String
    let selector: String
    let status: String
    let fresh: Bool
    let done: Int
    let failed: Int
    let pending: Int
    let createdAt: Int
    let delivered: Bool?
    let checks: [SpotCheck]
    let events: [SpotRoundEvent]
    var id: String { roundID }

    private enum CodingKeys: String, CodingKey {
        case round, selector, status, fresh, done, failed, pending, delivered, checks, events
        case roundID = "round_id"
        case createdAt = "created_at"
    }
}

struct SpotArtifactItem: Decodable, Identifiable {
    let name: String
    let path: String
    let purpose: String
    let bytes: Int
    var id: String { path }
}

struct SpotBatchDetail: Decodable {
    let batchID: String
    let name: String
    let language: String
    let rows: Int
    let receivedAt: Int
    let fileSHA256: String
    let warnings: [String]
    let rounds: [SpotRound]
    let artifacts: [SpotArtifactItem]

    private enum CodingKeys: String, CodingKey {
        case name, language, rows, warnings, rounds, artifacts
        case batchID = "batch_id"
        case receivedAt = "received_at"
        case fileSHA256 = "file_sha256"
    }
}

struct SpotHealthItem: Decodable, Identifiable {
    let name: String
    let ok: Bool
    let detail: String
    var id: String { name }
}

struct SpotHealthReport: Decodable {
    let ok: Bool
    let checks: [SpotHealthItem]
}


// MARK: - Outputs & Deliveries (Phase 4)

struct SpotDeliveryFile: Decodable, Identifiable {
    let name: String
    let role: String
    let sha256: String
    let bytes: Int
    var id: String { name }
}

struct SpotDelivery: Decodable, Identifiable {
    let packageID: String
    let jobID: String?
    let jobName: String
    let language: String
    let kind: String
    let version: String
    let rowsSpec: String
    let rowCount: Int
    let folder: String
    let folderExists: Bool
    let files: [SpotDeliveryFile]
    let dataSHA256: String
    let heldUnreleased: Bool
    let builtAt: Int
    let builtBy: String
    let sentAt: Int?
    let sentBy: String?
    let recipient: String
    let note: String
    let backfilled: Bool
    var id: String { packageID }

    private enum CodingKeys: String, CodingKey {
        case language, kind, version, folder, files, recipient, note, backfilled
        case packageID = "package_id"
        case jobID = "job_id"
        case jobName = "job_name"
        case rowsSpec = "rows_spec"
        case rowCount = "row_count"
        case folderExists = "folder_exists"
        case dataSHA256 = "data_sha256"
        case heldUnreleased = "held_unreleased"
        case builtAt = "built_at"
        case builtBy = "built_by"
        case sentAt = "sent_at"
        case sentBy = "sent_by"
    }
}

struct SpotDeliveriesResponse: Decodable {
    let deliveries: [SpotDelivery]
}
