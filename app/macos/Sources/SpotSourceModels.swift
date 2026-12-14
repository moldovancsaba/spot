import Foundation

// Phase 3 (steps 3.1-3.4): `inspect`, `sources`, `ingest`, and `languages`.

struct SpotLanguageGuess: Decodable {
    let code: String?
    let name: String
    let confidence: String
}

struct SpotInspectResult: Decodable {
    let file: String
    let fileName: String
    let fileBytes: Int
    let fileSHA256: String
    let worksheet: String
    let header: [String]
    let columns: [String: String]
    let warnings: [String]
    let rows: Int
    let withCategory: Int
    let withoutCategory: Int
    let unrecognisedFlags: Int
    let emptyText: Int
    let uniqueTexts: Int
    let duplicates: Int
    let hasFlagColumn: Bool
    let flagSummary: String
    let languageGuess: SpotLanguageGuess
    let willSplit: Bool
    let splitSize: Int
    let groups: Int
    let secondsPerRow: Double
    let estimatedSeconds: Int

    private enum CodingKeys: String, CodingKey {
        case file, worksheet, header, columns, warnings, rows, duplicates, groups
        case fileName = "file_name"
        case fileBytes = "file_bytes"
        case fileSHA256 = "file_sha256"
        case withCategory = "with_category"
        case withoutCategory = "without_category"
        case unrecognisedFlags = "unrecognised_flags"
        case emptyText = "empty_text"
        case uniqueTexts = "unique_texts"
        case hasFlagColumn = "has_flag_column"
        case flagSummary = "flag_summary"
        case languageGuess = "language_guess"
        case willSplit = "will_split"
        case splitSize = "split_size"
        case secondsPerRow = "seconds_per_row"
        case estimatedSeconds = "estimated_seconds"
    }
}

struct SpotSourceRecord: Decodable, Identifiable {
    let sourceID: String
    let fileName: String
    let fileSHA256: String
    let jobID: String?
    let kind: String
    let language: String
    let country: String
    let sender: String
    let purpose: String
    let rowCount: Int
    let withCategory: Int
    let withoutCategory: Int
    let batchesCreated: Int
    let receivedAt: Int
    let by: String
    var id: String { sourceID }

    private enum CodingKeys: String, CodingKey {
        case kind, language, country, sender, purpose, by
        case sourceID = "source_id"
        case fileName = "file_name"
        case fileSHA256 = "file_sha256"
        case jobID = "job_id"
        case rowCount = "row_count"
        case withCategory = "with_category"
        case withoutCategory = "without_category"
        case batchesCreated = "batches_created"
        case receivedAt = "received_at"
    }
}

struct SpotSourcesResponse: Decodable {
    let sources: [SpotSourceRecord]
}

struct SpotIngestResult: Decodable {
    let source: SpotSourceRecord
    let mode: String
    let groups: Int
    let jobID: String
    let journal: Int

    private enum CodingKeys: String, CodingKey {
        case source, mode, groups, journal
        case jobID = "job_id"
    }
}

// MARK: - Languages page (3.4)

struct SpotNoteFileMeta: Decodable, Identifiable {
    let path: String
    let lines: Int
    let words: Int
    var id: String { path }
}

struct SpotPackCandidate: Decodable {
    let version: String
    let core: String
    let notesLabel: String
    let sameAsLive: Bool
    let noteFiles: [SpotNoteFileMeta]

    private enum CodingKeys: String, CodingKey {
        case version, core
        case notesLabel = "notes_label"
        case sameAsLive = "same_as_live"
        case noteFiles = "note_files"
    }
}

struct SpotPackReleaseEntry: Decodable, Identifiable {
    let promptVersion: String?
    let on: String?
    let by: String?
    let basis: String?
    var id: String { "\(promptVersion ?? "")-\(on ?? "")" }

    private enum CodingKeys: String, CodingKey {
        case on, by, basis
        case promptVersion = "prompt_version"
    }
}

struct SpotLanguagePack: Decodable, Identifiable {
    let code: String
    let name: String
    let core: String
    let liveVersion: String
    let notesLabel: String
    let noteFiles: [SpotNoteFileMeta]
    let tested: Bool
    let released: Bool
    let releaseBasis: String?
    let evidence: String
    let releasedEntries: [SpotPackReleaseEntry]
    let paused: Bool
    let pauseReason: String?
    let pauseBy: String?
    let candidate: SpotPackCandidate?
    let history: [SpotHistoryEntry]
    let noise: SpotNoiseInfo?
    let jobs: Int
    let judgedRows: Int
    let pendingRows: Int
    let referenceSets: Int
    let deliveries: Int
    var id: String { code }

    private enum CodingKeys: String, CodingKey {
        case code, name, core, tested, released, evidence, paused, candidate, history, noise, jobs, deliveries
        case liveVersion = "live_version"
        case notesLabel = "notes_label"
        case noteFiles = "note_files"
        case releaseBasis = "release_basis"
        case releasedEntries = "released_entries"
        case pauseReason = "pause_reason"
        case pauseBy = "pause_by"
        case judgedRows = "judged_rows"
        case pendingRows = "pending_rows"
        case referenceSets = "reference_sets"
    }
}

struct SpotLanguagesResponse: Decodable {
    let languages: [SpotLanguagePack]
}
