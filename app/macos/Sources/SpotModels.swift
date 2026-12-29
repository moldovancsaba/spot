import Foundation

// What `python -m checker snapshot` returns. The app never judges a post and never loads the model.

enum SpotAppPage: String, CaseIterable, Identifiable {
    case dashboard
    case queue
    case control
    case intake
    case review
    case operations
    case reports
    case outputs
    case training
    case languages

    var id: String { rawValue }

    var title: String {
        switch self {
        case .dashboard: "Dashboard"
        case .queue: "Queue"
        case .control: "Control"
        case .intake: "Intake"
        case .review: "Review"
        case .operations: "Operations"
        case .reports: "Reports"
        case .outputs: "Outputs"
        case .training: "Training"
        case .languages: "Languages"
        }
    }
}

struct SpotPause: Decodable {
    let by: String
    let reason: String
    let at: Int
}

/// One batch as the worker has it: its newest round, and the file it produced.
struct SpotBatch: Decodable, Identifiable {
    let batchID: String
    let name: String
    let language: String
    let rows: Int
    let round: Int
    let done: Int
    let failed: Int
    let total: Int
    let at: Int
    let outcome: String
    let path: String?
    let verdicts: [String: Int]
    let problems: [String]
    /// "release": held until the owner releases the language or version (expected); "fault": needs a look.
    let hold: String?
    /// The newest round of this batch that was delivered; a newer round does not take it away.
    let deliveredRound: Int?
    /// Only on the round in work: its instruction version and whether it is a training test round.
    let version: String?
    let test: Bool?
    var id: String { batchID }

    private enum CodingKeys: String, CodingKey {
        case batchID = "batch_id"
        case name, language, rows, round, done, failed, total, at, outcome, path, verdicts, problems, hold
        case version, test
        case deliveredRound = "delivered_round"
    }
}

/// One part of a job: a batch that has been received, or one still waiting in the backlog.
struct SpotJobPart: Decodable, Identifiable {
    let file: String
    let first: Int
    let last: Int
    let kind: String
    let label: String
    let batchID: String?
    let outcome: String
    let rows: Int
    let done: Int
    let failed: Int
    let verdicts: [String: Int]
    let path: String?
    let problems: [String]
    let hold: String?
    let deliveredRound: Int?
    var id: String { file + "-\(first)" }

    private enum CodingKeys: String, CodingKey {
        case file, first, last, kind, label, outcome, rows, done, failed, verdicts, path, problems, hold
        case batchID = "batch_id"
        case deliveredRound = "delivered_round"
    }
}

struct SpotCounts: Decodable {
    let judged: Int
    /// Judged rows that had the other system's category: the base for agreement and dispute rates.
    let compared: Int
    let noCategory: Int
    let noCategoryAntisemitic: Int
    let verdicts: [String: Int]
    let disputeTypes: [String: Int]
    let categories: [String: Int]
    let antisemitic: Int
    let support: [String: Int]
    let quoteNotFound: Int
    let reused: Int
    /// Rows SPOT is not sure of: unsure about their category, or its own answer in doubt where they gave none.
    let spotUnsure: Int?

    private enum CodingKeys: String, CodingKey {
        case judged, compared, verdicts, categories, antisemitic, support, reused
        case spotUnsure = "spot_unsure"
        case noCategory = "no_category"
        case noCategoryAntisemitic = "no_category_antisemitic"
        case disputeTypes = "dispute_types"
        case quoteNotFound = "quote_not_found"
    }

    func verdict(_ key: String) -> Int { verdicts[key] ?? 0 }
    var unsure: Int { spotUnsure ?? verdict("unsure") }
    /// False for a job whose sheet had no categories from the sender: there is nothing to agree with or dispute.
    var hasTheirCategories: Bool { compared > 0 }
}

struct SpotHeldReason: Decodable, Identifiable {
    let reason: String
    let groups: Int
    var id: String { reason }
}

/// Trend lines for the metric cards, in ten-minute steps.
struct SpotHistory: Decodable {
    let at: [Int]
    let processed: [Double]
    let remaining: [Double]
    let progress: [Double]
    let secondsPerRow: [Double]
    let elapsed: [Double]
    let unsureShare: [Double]
    let disputeShare: [Double]
    let antisemiticShare: [Double]

    private enum CodingKeys: String, CodingKey {
        case at, processed, remaining, progress, elapsed
        case secondsPerRow = "seconds_per_row"
        case unsureShare = "unsure_share"
        case disputeShare = "dispute_share"
        case antisemiticShare = "antisemitic_share"
    }
}

/// A whole sheet that was sent, from its first batch to its last, however many batches it was cut into.
struct SpotJob: Decodable, Identifiable {
    let id: String
    let name: String
    let language: String
    let split: Bool
    let state: String
    let sheetRows: Int
    let flaggedRows: Int
    let unflaggedRows: Int
    let uncategorisedQueued: Int
    let totalRows: Int
    let processed: Int
    let failed: Int
    let remaining: Int
    let partsTotal: Int
    let partsDelivered: Int
    let partsProblem: Int
    let partsRunning: Int
    let partsQueued: Int
    let parts: [SpotJobPart]
    let counts: SpotCounts
    let secondsPerRow: Double?
    let modelSeconds: Int
    let startedAt: Int?
    let lastResultAt: Int?
    let etaSeconds: Int?
    let history: SpotHistory
    /// client, training or sample
    let kind: String?
    let partsHeldForRelease: Int?
    let heldReasons: [SpotHeldReason]?
    /// Rows still to judge in planned rounds, re-judging included.
    let workLeft: Int?
    let liveVersion: String?
    let liveRows: Int?
    let olderRows: Int?

    private enum CodingKeys: String, CodingKey {
        case id, name, language, split, state, processed, failed, remaining, parts, counts, history, kind
        case partsHeldForRelease = "parts_held_for_release"
        case heldReasons = "held_reasons"
        case workLeft = "work_left"
        case liveVersion = "live_version"
        case liveRows = "live_rows"
        case olderRows = "older_rows"
        case sheetRows = "sheet_rows"
        case flaggedRows = "flagged_rows"
        case unflaggedRows = "unflagged_rows"
        case uncategorisedQueued = "uncategorised_queued"
        case totalRows = "total_rows"
        case partsTotal = "parts_total"
        case partsDelivered = "parts_delivered"
        case partsProblem = "parts_problem"
        case partsRunning = "parts_running"
        case partsQueued = "parts_queued"
        case secondsPerRow = "seconds_per_row"
        case modelSeconds = "model_seconds"
        case startedAt = "started_at"
        case lastResultAt = "last_result_at"
        case etaSeconds = "eta_seconds"
    }

    /// True while the job is actively re-judging rows that only have an older prompt version.
    var isRejudging: Bool { (olderRows ?? 0) > 0 && (workLeft ?? 0) > 0 }
    /// Rows finished for the current pass: live-version rows while re-judging, otherwise all processed rows.
    var displayProcessed: Int { isRejudging ? (liveRows ?? processed) : processed }
    var progressPercent: Double { totalRows > 0 ? 100 * Double(displayProcessed) / Double(totalRows) : 0 }
    /// Batches whose current status is delivered (so delivered + in work + queued + held == partsTotal).
    var partsDoneCurrent: Int { parts.filter { $0.outcome == "delivered" }.count }
    var displayDeliveredBatches: Int { isRejudging ? partsDoneCurrent : partsDelivered }
    var isClientWork: Bool { (kind ?? "client") == "client" }
    /// False when the sheet had no categories from the sender: nothing to agree with or dispute.
    var hasTheirCategories: Bool { flaggedRows > 0 }
}

struct SpotWorkQueue: Decodable {
    let inboxFiles: Int
    let backlogFiles: Int
    let backlogRows: Int?
    let openRows: Int
    /// Rows left in the round in work.
    let currentRowsLeft: Int?

    private enum CodingKeys: String, CodingKey {
        case currentRowsLeft = "current_rows_left"
        case inboxFiles = "inbox_files"
        case backlogFiles = "backlog_files"
        case backlogRows = "backlog_rows"
        case openRows = "open_rows"
    }
}

struct SpotAlert: Decodable, Identifiable {
    let at: Int
    let kind: String
    let ref: String
    let detail: String
    var id: String { "\(at)-\(kind)-\(ref)" }
}

struct SpotModelState: Decodable {
    let up: Bool
    let loaded: Bool
    let name: String
}

struct SpotMemoryState: Decodable {
    let freePct: Int
    let swapUsedGB: Double

    private enum CodingKeys: String, CodingKey {
        case freePct = "free_pct"
        case swapUsedGB = "swap_used_gb"
    }
}

struct SpotLanguage: Decodable, Identifiable {
    let code: String
    let name: String
    let tested: Bool
    let paused: Bool?
    let liveVersion: String?
    let released: Bool?
    let releaseBasis: String?
    var id: String { code }

    private enum CodingKeys: String, CodingKey {
        case code, name, tested, paused, released
        case liveVersion = "live_version"
        case releaseBasis = "release_basis"
    }
}

/// One entry of the training log: everything done with the system, newest first.
struct SpotJournalEntry: Decodable, Identifiable {
    let id: Int
    let at: Int
    let kind: String
    let language: String?
    let version: String?
    let by: String
    let summary: String
}

struct SpotFolders: Decodable {
    let box: String
    let inbox: String
    let backlog: String
    let out: String
    let held: String
    let done: String
    let failed: String
    let data: String
    let logs: String
    let log: String
    let memoryLog: String

    private enum CodingKeys: String, CodingKey {
        case box, backlog, out, held, done, failed, data, logs, log
        case inbox = "in"
        case memoryLog = "memory_log"
    }
}

struct SpotSnapshot: Decodable {
    let at: Int
    let state: String
    let workerRunning: Bool
    let pause: SpotPause?
    let detail: String
    let current: SpotBatch?
    let secondsPerRow: Double?
    let queue: SpotWorkQueue
    let batches: [SpotBatch]
    let jobs: [SpotJob]
    let alerts: [SpotAlert]
    let log: [String]
    let model: SpotModelState
    let memory: SpotMemoryState
    let languages: [SpotLanguage]
    let journal: [SpotJournalEntry]?
    let folders: SpotFolders
    let next: SpotNext?
    let needs: [SpotNeed]?

    private enum CodingKeys: String, CodingKey {
        case at, state, pause, detail, current, queue, batches, jobs, alerts, log, model, memory, languages, folders
        case journal, next, needs
        case workerRunning = "worker_running"
        case secondsPerRow = "seconds_per_row"
    }
}
