import Foundation

// Expert answers in, errors out: what `checker references`, `feedback import` and `errors` return.

/// How the held-out part of a reference set was looked at. From then on it is practice and decides nothing.
struct SpotHeldOutSeen: Decodable {
    let how: String
    let journal: Int?
    let at: Int
    let by: String?
    let version: String?
}

struct SpotReferenceSet: Decodable, Identifiable {
    let name: String
    let language: String
    let judgedBy: String
    let provenance: String?
    let at: Int
    let posts: Int
    let cannotDecide: Int
    let parts: [String: Int]
    let job: String?
    let heldOutSeen: SpotHeldOutSeen?
    var id: String { name }
    var practice: Int { parts["practice"] ?? 0 }
    var heldOut: Int { parts["held_out"] ?? 0 }
    /// The held-out part can still decide one candidate.
    var heldOutOpen: Bool { heldOut > 0 && heldOutSeen == nil }
    var isPeopleJudged: Bool { (provenance ?? "people") == "people" }

    private enum CodingKeys: String, CodingKey {
        case name, language, provenance, at, posts, parts, job
        case judgedBy = "judged_by"
        case cannotDecide = "cannot_decide"
        case heldOutSeen = "held_out_seen"
    }
}

struct SpotReferenceSets: Decodable {
    let sets: [SpotReferenceSet]
    let versions: [String: [String]]
    let live: [String: String]
}

struct SpotImportResult: Decodable {
    let name: String
    let job: String
    let jobName: String
    let language: String
    let judgedBy: String
    let worksheet: String
    let rowsInSheet: Int
    let posts: Int
    let leftBlank: Int
    let blankWithNote: Int
    let cannotDecide: Int
    let alreadyPractice: Int
    let categories: [String: Int]
    let parts: [String: Int]
    let stored: Bool
    let copy: String?
    let journal: Int?

    private enum CodingKeys: String, CodingKey {
        case name, job, language, worksheet, posts, categories, parts, stored, copy, journal
        case jobName = "job_name"
        case judgedBy = "judged_by"
        case rowsInSheet = "rows_in_sheet"
        case leftBlank = "left_blank"
        case blankWithNote = "blank_with_note"
        case cannotDecide = "cannot_decide"
        case alreadyPractice = "already_practice"
    }
}

struct SpotErrorSpot: Decodable {
    let category: String
    let reason: String
    let quote: String
    let unsure: Bool
    let round: Int
}

struct SpotErrorReference: Decodable {
    let category: String
    let also: [String]
    let note: String
}

struct SpotErrorEntry: Decodable, Identifiable {
    let itemID: String
    let kind: String
    let part: String
    let batchID: String
    let rowNo: Int
    let spot: SpotErrorSpot
    let reference: SpotErrorReference
    let text: String?
    var id: String { itemID }

    var kindTitle: String { SpotErrorList.kindTitle(kind) }

    private enum CodingKeys: String, CodingKey {
        case kind, part, spot, reference, text
        case itemID = "item_id"
        case batchID = "batch_id"
        case rowNo = "row_no"
    }
}

struct SpotErrorList: Decodable {
    let reference: String
    let language: String
    let version: String
    let live: Bool
    let part: String
    let job: String?
    let judgedBy: String
    let heldOutSeen: SpotHeldOutSeen?
    let counts: [String: Int]
    let errors: [SpotErrorEntry]

    func count(_ key: String) -> Int { counts[key] ?? 0 }

    static func kindTitle(_ kind: String) -> String {
        switch kind {
        case "false_alarm": "False alarm"
        case "miss": "Missed"
        case "wrong_category": "Wrong category"
        default: kind
        }
    }

    private enum CodingKeys: String, CodingKey {
        case reference, language, version, live, part, job, counts, errors
        case judgedBy = "judged_by"
        case heldOutSeen = "held_out_seen"
    }
}


// MARK: - Training loop (steps 5.3-5.6): candidate, marks, test plan, decision, history

struct SpotNoteFile: Decodable, Identifiable {
    let path: String
    let content: String
    let lines: Int
    let words: Int
    let diff: [String]?
    var id: String { path }
}

struct SpotLiveVersionInfo: Decodable {
    let version: String
    let core: String
    let notesLabel: String
    let files: [SpotNoteFile]

    private enum CodingKeys: String, CodingKey {
        case version, core, files
        case notesLabel = "notes_label"
    }
}

struct SpotActiveRoundRef: Decodable, Identifiable {
    let roundID: String
    let status: String
    var id: String { roundID }

    private enum CodingKeys: String, CodingKey {
        case status
        case roundID = "round_id"
    }
}

struct SpotCandidateInfo: Decodable {
    let version: String
    let core: String
    let notesLabel: String
    let sameAsLive: Bool
    let files: [SpotNoteFile]
    let activeRounds: [SpotActiveRoundRef]

    private enum CodingKeys: String, CodingKey {
        case version, core, files
        case notesLabel = "notes_label"
        case sameAsLive = "same_as_live"
        case activeRounds = "active_rounds"
    }
}

struct SpotNoiseInfo: Decodable {
    let journal: Int
    let at: Int
    let by: String
    let changed: Int
    let total: Int
    let rate: Double
    let note: String
}

struct SpotMarkRule: Decodable, Identifiable {
    let id: String
    let label: String
    let part: String
    let metric: String
    let op: String
    let compare: String?
    let delta: Double?
    let target: Double?
}

struct SpotMarksEntry: Decodable {
    let id: Int
    let at: Int
    let by: String
    let reference: String
    let candidate: String
    let beforeResults: Bool?
    let note: String?
    let rules: [SpotMarkRule]

    private enum CodingKeys: String, CodingKey {
        case id, at, by, reference, candidate, note, rules
        case beforeResults = "before_results"
    }
}

struct SpotMarkResult: Decodable, Identifiable {
    let id: String
    let label: String
    let part: String
    let metric: String
    let op: String
    let passed: Bool
    let detail: String
}

struct SpotDecisionEntry: Decodable {
    let journal: Int
    let at: Int
    let by: String
    let summary: String
    let passed: Bool
    let heldOutBlocked: Bool?
    let reference: String
    let candidate: String
    let marksJournal: Int?
    let results: [SpotMarkResult]

    private enum CodingKeys: String, CodingKey {
        case journal, at, by, summary, passed, reference, candidate, results
        case heldOutBlocked = "held_out_blocked"
        case marksJournal = "marks_journal"
    }
}

struct SpotTestRoundProgress: Decodable, Identifiable {
    let roundID: String
    let version: String
    let status: String
    let done: Int
    let failed: Int
    let pending: Int
    let total: Int
    var id: String { roundID }

    private enum CodingKeys: String, CodingKey {
        case version, status, done, failed, pending, total
        case roundID = "round_id"
    }
}

struct SpotTestPlan: Decodable {
    let planID: String
    let language: String
    let candidateVersion: String
    let liveVersion: String
    let reference: String
    let part: String
    let rows: Int
    let heldOutRows: Int
    let practiceRows: Int
    let candidateRound: String
    let liveTestRound: String?
    let marksJournal: Int
    let status: String
    let decisionJournal: Int?
    let createdAt: Int
    let roundProgress: [SpotTestRoundProgress]?

    private enum CodingKeys: String, CodingKey {
        case language, reference, part, rows, status
        case planID = "plan_id"
        case candidateVersion = "candidate_version"
        case liveVersion = "live_version"
        case heldOutRows = "held_out_rows"
        case practiceRows = "practice_rows"
        case candidateRound = "candidate_round"
        case liveTestRound = "live_test_round"
        case marksJournal = "marks_journal"
        case decisionJournal = "decision_journal"
        case createdAt = "created_at"
        case roundProgress = "round_progress"
    }
}

struct SpotHistoryEntry: Decodable, Identifiable {
    let version: String
    let notesLabel: String?
    let core: String?
    let until: String?
    let replacedBy: String?
    let reason: String?
    let by: String?
    let canRollback: Bool
    var id: String { "\(version)-\(until ?? "")" }

    private enum CodingKeys: String, CodingKey {
        case version, core, until, reason, by
        case notesLabel = "notes_label"
        case replacedBy = "replaced_by"
        case canRollback = "can_rollback"
    }
}

struct SpotCandidateState: Decodable {
    let language: String
    let name: String
    let tested: Bool
    let released: Bool
    let releaseBasis: String?
    let live: SpotLiveVersionInfo
    let candidate: SpotCandidateInfo?
    let canEdit: Bool
    let canPromote: Bool
    let promoteBlockedReason: String?
    let noise: SpotNoiseInfo?
    let marks: SpotMarksEntry?
    let testPlan: SpotTestPlan?
    let decision: SpotDecisionEntry?
    let history: [SpotHistoryEntry]

    private enum CodingKeys: String, CodingKey {
        case language, name, tested, released, live, candidate, noise, marks, decision, history
        case releaseBasis = "release_basis"
        case canEdit = "can_edit"
        case canPromote = "can_promote"
        case promoteBlockedReason = "promote_blocked_reason"
        case testPlan = "test_plan"
    }
}


// MARK: - Lessons, local candidate draft & filterable training log (steps 5.7-5.8)

struct SpotDraftSuggestion: Decodable, Identifiable {
    let action: String
    let file: String
    let proposedLine: String
    let why: String
    let targetsErrors: [String]
    let suggestion: Bool
    var id: String { "\(file)|\(action)|\(proposedLine)" }

    private enum CodingKeys: String, CodingKey {
        case action, file, why, suggestion
        case proposedLine = "proposed_line"
        case targetsErrors = "targets_errors"
    }
}

struct SpotDraftResult: Decodable {
    let language: String
    let reference: String
    let analyzedVersion: String
    let model: String
    let localOnly: Bool
    let requiresOwnerApproval: Bool
    let seconds: Double
    let errorsAnalyzed: Int
    let lessonsUsed: Int
    let summary: String
    let suggestions: [SpotDraftSuggestion]

    private enum CodingKeys: String, CodingKey {
        case language, reference, model, seconds, summary, suggestions
        case analyzedVersion = "analyzed_version"
        case localOnly = "local_only"
        case requiresOwnerApproval = "requires_owner_approval"
        case errorsAnalyzed = "errors_analyzed"
        case lessonsUsed = "lessons_used"
    }
}

struct SpotLessonEntry: Decodable, Identifiable {
    let lessonID: String
    let language: String
    let reference: String
    let fromVersion: String
    let toVersion: String
    let addedLines: [String]
    let removedLines: [String]
    let fixedIDs: [String]
    let regressedIDs: [String]
    let unchangedCount: Int
    let netDelta: Int
    let verdict: String
    let summary: String
    let createdAt: Int
    let by: String
    var id: String { lessonID }

    private enum CodingKeys: String, CodingKey {
        case language, reference, verdict, summary, by
        case lessonID = "lesson_id"
        case fromVersion = "from_version"
        case toVersion = "to_version"
        case addedLines = "added_lines"
        case removedLines = "removed_lines"
        case fixedIDs = "fixed_ids"
        case regressedIDs = "regressed_ids"
        case unchangedCount = "unchanged_count"
        case netDelta = "net_delta"
        case createdAt = "created_at"
    }
}

struct SpotLessonsResponse: Decodable {
    let lessons: [SpotLessonEntry]
}

struct SpotJournalRow: Decodable, Identifiable {
    let id: Int
    let at: Int
    let kind: String
    let language: String?
    let version: String?
    let by: String
    let summary: String
    let detailsJSON: String?

    private enum CodingKeys: String, CodingKey {
        case id, at, kind, language, version, by, summary
        case detailsJSON = "details_json"
    }
}

struct SpotJournalFacets: Decodable {
    let total: Int
    let kinds: [String]
    let languages: [String]
    let versions: [String]
    let actors: [String]
}

struct SpotJournalPage: Decodable {
    let entries: [SpotJournalRow]
    let facets: SpotJournalFacets
}
