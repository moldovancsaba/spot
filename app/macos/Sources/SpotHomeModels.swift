import Foundation

// The goldfish home (UI review Phase 1): what runs next and what only the owner can do, from `snapshot`.

struct SpotNextRound: Decodable, Identifiable {
    let roundID: String
    let batchID: String
    let name: String
    let job: String
    let jobName: String
    let language: String
    let round: Int
    let version: String
    let test: Bool
    let selector: String
    let status: String
    let rowsLeft: Int
    let now: Bool
    let startsInS: Int?
    let doneInS: Int?
    var id: String { roundID }

    private enum CodingKeys: String, CodingKey {
        case name, job, language, round, version, test, selector, status, now
        case roundID = "round_id"
        case batchID = "batch_id"
        case jobName = "job_name"
        case rowsLeft = "rows_left"
        case startsInS = "starts_in_s"
        case doneInS = "done_in_s"
    }
}

struct SpotWaitingLanguage: Decodable, Identifiable {
    let language: String
    let name: String
    let rounds: Int
    let rows: Int
    let by: String?
    let reason: String?
    let at: Int?
    var id: String { language }
}

struct SpotNext: Decodable {
    let paused: Bool
    let rounds: [SpotNextRound]
    let waiting: [SpotWaitingLanguage]
    let error: String?
    // the owner's order (UI review Phase 2)
    let jobs: [SpotQueueJob]?
    let share: [String: Int]?
    let orderError: String?
    let workerFollowsOrder: Bool?

    private enum CodingKeys: String, CodingKey {
        case paused, rounds, waiting, error, jobs, share
        case orderError = "order_error"
        case workerFollowsOrder = "worker_follows_order"
    }
}

/// A job with open rounds, in the worker's order: its priority, whether it waits, and when it is done.
struct SpotQueueJob: Decodable, Identifiable {
    let job: String
    let name: String
    let language: String
    let kind: String
    let priority: Int
    let paused: SpotPause?
    let languagePaused: Bool
    let rounds: Int
    let rowsLeft: Int
    let tests: Int
    let now: Bool
    let startsInS: Int?
    let doneInS: Int?
    var id: String { job }

    private enum CodingKeys: String, CodingKey {
        case job, name, language, kind, priority, paused, rounds, tests, now
        case languagePaused = "language_paused"
        case rowsLeft = "rows_left"
        case startsInS = "starts_in_s"
        case doneInS = "done_in_s"
    }
}

struct SpotNeedAction: Decodable {
    let label: String
    let command: [String]?
    let page: String?
    let batch: String?
    let folder: String?
    let confirm: String?
}

/// Something only the owner can do. level: act (something is stopped or broken), decide (an owner decision),
/// waiting (on someone outside, with what to do when it arrives).
struct SpotNeed: Decodable, Identifiable {
    let key: String
    let level: String
    let title: String
    let detail: String
    let action: SpotNeedAction
    var id: String { key }
}
