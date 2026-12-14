import AppKit
import Foundation
import UniformTypeIdentifiers

// The app's single link to {spot}. It reads `python -m checker ...` and sends the same commands a terminal
// would. The 24/7 worker is a launch agent of its own: opening, closing or quitting this app does not start,
// stop or pause it.

struct SpotCommandResult: Sendable {
    let status: Int32
    let output: Data
    let error: String
}

enum SpotShell {
    static func run(_ executable: String, _ arguments: [String], directory: String? = nil) async -> SpotCommandResult {
        await Task.detached(priority: .userInitiated) {
            let process = Process()
            process.executableURL = URL(fileURLWithPath: executable)
            process.arguments = arguments
            if let directory { process.currentDirectoryURL = URL(fileURLWithPath: directory) }
            let out = Pipe(), err = Pipe()
            process.standardOutput = out
            process.standardError = err
            do { try process.run() } catch {
                return SpotCommandResult(status: -1, output: Data(), error: error.localizedDescription)
            }
            // read before waiting: a full pipe would otherwise block the command for ever
            let output = out.fileHandleForReading.readDataToEndOfFile()
            let errors = err.fileHandleForReading.readDataToEndOfFile()
            process.waitUntilExit()
            return SpotCommandResult(status: process.terminationStatus, output: output,
                                     error: String(decoding: errors, as: UTF8.self))
        }.value
    }
}

@MainActor
final class SpotCoreService: ObservableObject {
    static let serviceName = "com.spot.checker"

    @Published var currentPage: SpotAppPage = .dashboard
    @Published var snapshot: SpotSnapshot?
    @Published var loadError = ""
    @Published var lastRefreshAt: Date?
    @Published var actionMessage = ""
    @Published var busy = false

    @Published var selectedJobID = ""
    @Published var selectedBatchID = ""

    // Review: every checked row of the selected job
    @Published var rowsPage: SpotRowsPage?
    @Published var rowView = "all"
    @Published var rowTheirFlag = ""
    @Published var rowSupport = ""
    @Published var rowVersion = ""
    @Published var rowCategory = ""
    @Published var rowSearch = ""
    @Published var rowOffset = 0
    @Published var rowsMessage = ""
    @Published var loadingRows = false
    @Published var selectedRowID: String?
    @Published var rowDetail: SpotRowDetail?

    @Published var jobReport: SpotJobReport?
    @Published var reportVersion = ""
    @Published var reportCategory = ""
    @Published var loadingReport = false
    @Published var reportMessage = ""
    // Outputs & Deliveries (Phase 4)
    @Published var deliveries: [SpotDelivery]?
    @Published var loadingDeliveries = false
    @Published var outputsMessage = ""
    @Published var outputsIsError = false
    @Published var packageJobID = ""
    @Published var packageKind = "experts-check"
    @Published var packageRows = "1-500"
    @Published var packageName = ""
    @Published var packageRecipient = ""
    @Published var packageNote = ""
    @Published var pendingSendPackage: SpotDelivery?
    @Published var sendRecipient = ""
    @Published var sendNote = ""
    // Sources & Languages (Phase 3)
    @Published var sourceFile: URL?
    @Published var sourceInspect: SpotInspectResult?
    @Published var inspectingSource = false
    @Published var sourceKind = "client"
    @Published var sourceCountry = ""
    @Published var sourceSender = ""
    @Published var sourcePurpose = ""
    @Published var sourceMessage = ""
    @Published var sourceIsError = false
    @Published var sourcesList: [SpotSourceRecord]?
    @Published var loadingSources = false
    @Published var languagesOverview: [SpotLanguagePack]?
    @Published var loadingLanguages = false
    @Published var languagesMessage = ""
    /// Which jobs the lists show: "client" (the sender's work), "other" (training and samples) or "all".
    @Published var jobKindFilter = "client"
    // Training: expert answers in, errors out, and the training loop (5.3-5.6)
    @Published var trainingTab = "loop"
    @Published var trainingLanguage = ""
    @Published var candidateState: SpotCandidateState?
    @Published var loadingCandidate = false
    @Published var loopMessage = ""
    @Published var loopIsError = false
    @Published var candidateFromVersion = "live"
    @Published var selectedCandidateFile = ""
    @Published var candidateDraftText = ""
    @Published var showCandidateDiff = false
    @Published var testReference = ""
    @Published var testPart = "all"
    @Published var testWithBaseline = true
    @Published var noiseChanged = ""
    @Published var noiseTotal = ""
    @Published var noiseNote = ""
    @Published var promoteReason = ""
    @Published var promoteRejudgeDone = true
    @Published var promoteOverride = false
    @Published var confirmPromote = false
    @Published var confirmDropCandidate = false
    @Published var dropReason = ""
    @Published var pendingRollback: SpotHistoryEntry?
    @Published var rollbackReason = ""
    @Published var rollbackRejudgeDone = true
    // Lessons, local draft & filterable Training Log (5.7-5.8)
    @Published var draftResult: SpotDraftResult?
    @Published var draftingSuggestions = false
    @Published var lessonsList: [SpotLessonEntry]?
    @Published var loadingLessons = false
    @Published var journalPage: SpotJournalPage?
    @Published var loadingJournal = false
    @Published var journalKind = ""
    @Published var journalLanguage = ""
    @Published var journalVersion = ""
    @Published var journalActor = ""
    @Published var journalSearch = ""
    @Published var journalLimit = 100
    @Published var expandedJournalIDs: Set<Int> = []
    @Published var journalMessage = ""
    @Published var referenceSets: SpotReferenceSets?
    @Published var loadingReferences = false
    @Published var trainingMessage = ""
    @Published var errorReference = ""
    @Published var errorVersion = "live"
    @Published var errorPart = "practice"
    @Published var errorKind = ""
    @Published var errorList: SpotErrorList?
    @Published var loadingErrors = false
    @Published var errorsMessage = ""
    @Published var selectedErrorID: String?
    @Published var importFile: URL?
    @Published var importJobID = ""
    @Published var importName = ""
    @Published var importResult: SpotImportResult?
    @Published var importMessage = ""
    @Published var confirmHeldOut = false
    // Home: a need or a language pause waiting for the owner's yes
    @Published var pendingNeed: SpotNeed?
    @Published var pendingLanguage: SpotLanguage?
    // Queue: a job pause or resume waiting for the owner's yes
    @Published var pendingJob: SpotQueueJob?
    @Published var batchDetail: SpotBatchDetail?
    @Published var healthReport: SpotHealthReport?
    @Published var checkingHealth = false

    @Published var uploadLanguage = UserDefaults.standard.string(forKey: "spot.intake.language") ?? ""
    @Published var roundSelector = "disputes"
    private var languageSettled = false
    @Published var roundFresh = true
    @Published var settingsMessage = ""
    @Published var settingsIsError = false

    static let appConfigURL = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent(".config/spot/app.json")

    static var bundledRepoPath: String {
        Bundle.main.object(forInfoDictionaryKey: "SpotRepoPath") as? String ?? "/Users/Shared/Projects/spot"
    }

    /// Reads the project folder from ~/.config/spot/app.json first so moving the checkout never needs a rebuild.
    @Published var repoPath: String = SpotCoreService.loadConfiguredRepoPath()
    private var monitor: Task<Void, Never>?

    static func loadConfiguredRepoPath() -> String {
        if let data = try? Data(contentsOf: appConfigURL),
           let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
           let configured = obj["repo_path"] as? String,
           !configured.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            return configured.trimmingCharacters(in: .whitespacesAndNewlines)
        }
        return bundledRepoPath
    }

    // MARK: - Reading

    func startMonitoring() {
        guard monitor == nil else { return }
        monitor = Task { [weak self] in
            while !Task.isCancelled {
                await self?.refreshRuntimeSnapshot()
                try? await Task.sleep(for: .seconds(5))
            }
        }
    }

    private var interpreter: String {
        // the readably named copy the service uses; plain python only before the service was ever installed
        let named = repoPath + "/.venv/bin/spot-checker"
        return FileManager.default.isExecutableFile(atPath: named) ? named : repoPath + "/.venv/bin/python"
    }

    private func checker(_ arguments: [String]) async -> SpotCommandResult {
        await SpotShell.run(interpreter, ["-B", "-m", "checker"] + arguments, directory: repoPath)
    }

    private func read<T: Decodable>(_ type: T.Type, _ arguments: [String]) async -> (T?, String) {
        let result = await checker(arguments)
        guard result.status == 0 else { return (nil, String(result.error.suffix(400))) }
        do {
            return (try JSONDecoder().decode(T.self, from: result.output), "")
        } catch {
            return (nil, "The checker sent something this app cannot read: \(error)")
        }
    }

    func refreshRuntimeSnapshot() async {
        let (value, problem) = await read(SpotSnapshot.self, ["snapshot"])
        if let value {
            snapshot = value
            lastRefreshAt = Date()
            loadError = ""
            if !value.jobs.contains(where: { $0.id == selectedJobID }) {
                // client work first: the core lists it before training and samples
                selectedJobID = value.jobs.first?.id ?? ""
                fitRoundSelector()
            }
            if !languageSettled {
                // start on the language used last, unless it is paused; then on the first running one
                languageSettled = true
                let running = value.languages.filter { !($0.paused ?? false) }
                if !running.contains(where: { $0.code == uploadLanguage }) {
                    uploadLanguage = running.first?.code ?? value.languages.first?.code ?? ""
                }
            }
        } else {
            loadError = "Cannot read the checker: " + problem
        }
    }

    // MARK: - Selection and navigation

    var activeJob: SpotJob? {
        snapshot?.jobs.first { $0.id == selectedJobID } ?? snapshot?.jobs.first
    }

    var currentBatch: SpotBatch? { snapshot?.current }

    var visibleJobs: [SpotJob] {
        let all = snapshot?.jobs ?? []
        switch jobKindFilter {
        case "client": return all.filter(\.isClientWork)
        case "other": return all.filter { !$0.isClientWork }
        default: return all
        }
    }

    /// Jobs for the job pickers: the visible ones, and the selected job even when the filter hides it.
    var pickerJobs: [SpotJob] {
        var list = visibleJobs
        if let job = activeJob, !list.contains(where: { $0.id == job.id }) { list.insert(job, at: 0) }
        return list
    }

    func navigate(to page: SpotAppPage) {
        currentPage = page
        // a page never waits for a Refresh press to show what it is for
        switch page {
        case .intake where sourcesList == nil && !loadingSources: Task { await loadSources() }
        case .review where rowsPage == nil && !loadingRows: Task { await loadRows() }
        case .reports where jobReport == nil && !loadingReport: Task { await loadReport() }
        case .outputs where deliveries == nil && !loadingDeliveries: Task { await loadDeliveries() }
        case .operations where batchDetail == nil: Task { await loadBatchDetail() }
        case .languages where languagesOverview == nil && !loadingLanguages: Task { await loadLanguagesOverview() }
        case .training:
            if referenceSets == nil && !loadingReferences { Task { await loadReferences() } }
            if candidateState == nil && !loadingCandidate { Task { await loadCandidateState() } }
            if lessonsList == nil && !loadingLessons { Task { await loadLessons() } }
            if journalPage == nil && !loadingJournal { Task { await loadJournal() } }
        default: break
        }
    }

    /// The rounds that make sense for the selected job: no disputes where the sender gave no categories.
    var roundChoices: [(key: String, title: String)] {
        if activeJob?.hasTheirCategories ?? true {
            return [("disputes", "disputed rows"), ("unsure", "unsure rows"),
                    ("unfinished", "rows without a decision"), ("all", "all rows")]
        }
        return [("unsure", "rows SPOT is not sure of"), ("unfinished", "rows without a decision"), ("all", "all rows")]
    }

    func fitRoundSelector() {
        if !roundChoices.contains(where: { $0.key == roundSelector }) {
            roundSelector = roundChoices.first?.key ?? "all"
        }
    }

    func selectJob(_ id: String) {
        guard id != selectedJobID else { return }
        selectedJobID = id
        selectedBatchID = ""
        batchDetail = nil
        jobReport = nil
        rowsPage = nil
        rowDetail = nil
        selectedRowID = nil
        rowOffset = 0
        rowTheirFlag = ""
        rowVersion = ""
        rowCategory = ""
        reportVersion = ""
        reportCategory = ""
        reportMessage = ""
        fitRoundSelector()
    }

    func openRows(job: String, view: String = "all", version: String = "", category: String = "") {
        selectJob(job)
        rowView = view
        rowVersion = version
        rowCategory = category
        rowOffset = 0
        navigate(to: .review)
        Task { await loadRows() }
    }

    func openReport(job: String) {
        selectJob(job)
        navigate(to: .reports)
        Task { await loadReport() }
    }

    func openBatch(_ batchID: String) {
        selectedBatchID = batchID
        batchDetail = nil
        navigate(to: .operations)
        Task { await loadBatchDetail() }
    }

    // MARK: - Review rows

    func loadRows(resetOffset: Bool = false) async {
        guard let job = activeJob else { return }
        if resetOffset { rowOffset = 0 }
        loadingRows = true
        defer { loadingRows = false }
        let (value, problem) = await read(SpotRowsPage.self, [
            "rows", job.id, "--view", rowView, "--their", rowTheirFlag, "--support", rowSupport,
            "--version", rowVersion, "--category", rowCategory,
            "--search=\(rowSearch)", "--offset", "\(rowOffset)", "--limit", "100",
        ])
        if let value {
            guard value.jobID == activeJob?.id else { return }  // another job was chosen meanwhile
            rowsPage = value
            rowOffset = value.offset
            rowsMessage = ""
        } else {
            rowsMessage = problem
        }
    }

    func changeRowPage(_ direction: Int) async {
        rowOffset = max(0, rowOffset + direction * 100)
        await loadRows()
    }

    func openRow(_ row: SpotRowSummary) async {
        selectedRowID = row.id
        let (value, problem) = await read(SpotRowDetail.self, ["row", row.batchID, "\(row.rowNo)"])
        guard selectedRowID == row.id else { return }  // a newer click won
        rowDetail = value
        if value == nil { rowsMessage = problem }
    }

    // MARK: - Reports, operations, health

    func loadReport() async {
        guard let job = activeJob else { return }
        loadingReport = true
        defer { loadingReport = false }
        let (value, problem) = await read(SpotJobReport.self, [
            "report", job.id, "--version", reportVersion, "--category", reportCategory,
        ])
        if let value {
            guard value.jobID == activeJob?.id else { return }  // another job was chosen meanwhile
            jobReport = value
            reportMessage = ""
        } else {
            reportMessage = problem
        }
    }

    /// The batch shown in Operations: the chosen one, else the one being checked, else the newest of the job.
    var operationsBatchID: String {
        if !selectedBatchID.isEmpty { return selectedBatchID }
        let received = activeJob?.parts.compactMap(\.batchID) ?? []
        if let current = currentBatch?.batchID, received.contains(current) { return current }
        return received.last ?? ""
    }

    func loadBatchDetail() async {
        let id = operationsBatchID
        guard !id.isEmpty else {
            batchDetail = nil
            return
        }
        let (value, problem) = await read(SpotBatchDetail.self, ["batch", id])
        batchDetail = value
        if value == nil { actionMessage = problem }
    }

    func runHealthCheck() async {
        checkingHealth = true
        defer { checkingHealth = false }
        let (value, problem) = await read(SpotHealthReport.self, ["doctor"])
        healthReport = value
        if value == nil { actionMessage = problem }
    }

    // MARK: - Commands

    var canPause: Bool { snapshot != nil && snapshot?.pause == nil }
    var canResume: Bool { snapshot?.pause != nil }
    var serviceRunning: Bool { snapshot?.workerRunning ?? false }

    private func act(_ arguments: [String], success: String) async {
        busy = true
        defer { busy = false }
        let result = await checker(arguments)
        actionMessage = result.status == 0 ? success : String(result.error.suffix(400))
        await refreshRuntimeSnapshot()
    }

    func pauseProcessing() async {
        await act(["pause"], success: "Paused. The row in progress is finished first. A restart keeps the pause.")
    }

    func resumeProcessing() async {
        await act(["resume"], success: "Resumed.")
    }

    /// Another round over some rows of a batch. Earlier answers are kept; the newest one is delivered.
    func planRound() async {
        let id = operationsBatchID
        guard !id.isEmpty else { return }
        var arguments = ["round", id, "--select", roundSelector]
        if roundFresh { arguments.append("--fresh") }
        await act(arguments, success: "Round planned. The worker takes it after the batch it is on.")
        await loadBatchDetail()
    }

    private var launchTarget: String { "gui/\(getuid())/\(Self.serviceName)" }
    private var servicePlist: String { NSHomeDirectory() + "/Library/LaunchAgents/\(Self.serviceName).plist" }

    func startService() async {
        busy = true
        defer { busy = false }
        var result = await SpotShell.run("/bin/launchctl", ["kickstart", launchTarget])
        if result.status != 0 {
            result = await SpotShell.run("/bin/launchctl", ["bootstrap", "gui/\(getuid())", servicePlist])
        }
        actionMessage = result.status == 0 ? "The 24/7 service was started."
            : "The service could not be started: \(result.error.isEmpty ? "it may not be installed" : result.error)"
        try? await Task.sleep(for: .seconds(2))
        await refreshRuntimeSnapshot()
    }

    /// Ends the worker and lets launchd start it again. It finishes the row in progress first.
    func restartService() async {
        busy = true
        defer { busy = false }
        actionMessage = "Restarting: the row in progress is finished first…"
        let result = await SpotShell.run("/bin/launchctl", ["kill", "SIGTERM", launchTarget])
        actionMessage = result.status == 0
            ? "Restart asked. The service comes back within about a minute and resumes where it was."
            : "The service could not be restarted: \(result.error)"
        try? await Task.sleep(for: .seconds(3))
        await refreshRuntimeSnapshot()
    }

    func pickAndSubmitWorkbook() async {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = UTType(filenameExtension: "xlsx").map { [$0] } ?? []
        panel.allowsMultipleSelection = false
        panel.message = "Choose a sheet of flagged posts (.xlsx)"
        guard panel.runModal() == .OK, let file = panel.url else { return }
        UserDefaults.standard.set(uploadLanguage, forKey: "spot.intake.language")
        await act(["submit", file.path, "--language", uploadLanguage],
                  success: "\(file.lastPathComponent) received. It is checked ahead of the backlog.")
    }

    // MARK: - Files

    func openFolder(_ path: String) { NSWorkspace.shared.open(URL(fileURLWithPath: path)) }
    func openFile(_ path: String) { NSWorkspace.shared.open(URL(fileURLWithPath: path)) }
    func reveal(_ path: String) { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: path)]) }

    func openLogs() { if let log = snapshot?.folders.log { openFile(log) } }
    func openMemoryLog() { if let log = snapshot?.folders.memoryLog { openFile(log) } }
    func openResultsFolder() { if let out = snapshot?.folders.out { openFolder(out) } }
    func openHeldFolder() { if let held = snapshot?.folders.held { openFolder(held) } }

    // MARK: - Words for states

    var stateLabel: String {
        switch snapshot?.state {
        case "processing": "PROCESSING"
        case "idle": "IDLE"
        case "pausing": "PAUSING"
        case "paused": "PAUSED"
        case "waiting_for_model": "WAITING"
        case "system_fault", "error": "FAULT"
        case "stopped_early": "STOPPED EARLY"
        case "not_running": "NOT RUNNING"
        case .some(let other): other.uppercased()
        case .none: "-"
        }
    }

    var stateExplanation: String {
        guard let snapshot else { return "Reading the checker…" }
        if let pause = snapshot.pause {
            return pause.by == "safeguard" ? "{spot} paused itself: \(pause.reason)" : pause.reason
        }
        switch snapshot.state {
        case "processing": return "The 24/7 worker is judging posts."
        case "idle": return "The 24/7 worker is running and nothing is waiting."
        case "waiting_for_model": return "Waiting for the model server. \(snapshot.detail)"
        case "system_fault", "error": return "A problem; the worker retries by itself. \(snapshot.detail)"
        case "not_running": return "The 24/7 service is not running."
        default: return snapshot.detail
        }
    }
}

// MARK: - Training: expert answers in, errors out

extension SpotCoreService {
    func loadReferences() async {
        loadingReferences = true
        defer { loadingReferences = false }
        let (value, problem) = await read(SpotReferenceSets.self, ["references", "--json"])
        if let value {
            referenceSets = value
            trainingMessage = ""
            if !value.sets.contains(where: { $0.name == errorReference }) {
                errorReference = value.sets.first?.name ?? ""
            }
        } else {
            trainingMessage = problem
        }
    }

    var errorSet: SpotReferenceSet? { referenceSets?.sets.first { $0.name == errorReference } }

    /// The versions that have answers in the chosen set's language, newest first.
    var errorVersions: [String] { referenceSets?.versions[errorSet?.language ?? ""] ?? [] }

    /// Showing a held-out part that can still decide a candidate spends it: it is practice from then on.
    var errorsWouldOpenHeldOut: Bool { errorPart != "practice" && (errorSet?.heldOutOpen ?? false) }

    var shownErrors: [SpotErrorEntry] {
        guard let list = errorList else { return [] }
        return errorKind.isEmpty ? list.errors : list.errors.filter { $0.kind == errorKind }
    }

    var selectedError: SpotErrorEntry? { errorList?.errors.first { $0.id == selectedErrorID } }

    func loadErrors() async {
        guard !errorReference.isEmpty else { return }
        let asked = [errorReference, errorVersion, errorPart]
        loadingErrors = true
        defer { loadingErrors = false }
        let (value, problem) = await read(SpotErrorList.self,
                                          ["errors", errorVersion, "--reference", errorReference, "--part", errorPart, "--json"])
        guard asked == [errorReference, errorVersion, errorPart] else { return }  // another choice was made meanwhile
        if let value {
            errorList = value
            errorsMessage = ""
            selectedErrorID = value.errors.first?.id
        } else {
            errorList = nil
            errorsMessage = problem
        }
        if errorPart != "practice" { await loadReferences() }  // the held-out part is now marked as looked at
    }

    func chooseExpertAnswers() async {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = UTType(filenameExtension: "xlsx").map { [$0] } ?? []
        panel.allowsMultipleSelection = false
        panel.message = "Choose the experts' returned sheet (.xlsx)"
        guard panel.runModal() == .OK, let file = panel.url else { return }
        importFile = file
        importResult = nil
        importMessage = ""
        if importJobID.isEmpty { importJobID = activeJob?.id ?? "" }
        await checkImport()
    }

    private var importArguments: [String]? {
        guard let file = importFile, !importJobID.isEmpty else { return nil }
        var arguments = ["feedback", "import", file.path, "--job", importJobID, "--json"]
        let name = importName.trimmingCharacters(in: .whitespaces)
        if !name.isEmpty { arguments += ["--name", name] }
        return arguments
    }

    /// Reads and checks the sheet against the job; stores nothing.
    func checkImport() async {
        guard let arguments = importArguments else { return }
        busy = true
        defer { busy = false }
        let (value, problem) = await read(SpotImportResult.self, arguments + ["--check"])
        importResult = value
        importMessage = value == nil ? problem : ""
    }

    /// Stores the checked sheet as a reference set: never changed afterwards, logged.
    func storeImport() async {
        guard let arguments = importArguments, importResult?.stored == false else { return }
        busy = true
        defer { busy = false }
        let (value, problem) = await read(SpotImportResult.self, arguments)
        guard let value else { importMessage = problem; return }
        importResult = value
        importMessage = "Stored as '\(value.name)' (training log \(value.journal ?? 0)). Its practice errors are shown below."
        errorReference = value.name
        errorPart = "practice"
        errorVersion = "live"
        await loadReferences()
        await loadErrors()
    }
}

// MARK: - Home: Now / Next / Needs you

extension SpotCoreService {
    func folderPath(_ name: String) -> String? {
        guard let folders = snapshot?.folders else { return nil }
        switch name {
        case "in": return folders.inbox
        case "backlog": return folders.backlog
        case "out": return folders.out
        case "held": return folders.held
        case "done": return folders.done
        case "failed": return folders.failed
        case "logs": return folders.logs
        case "data": return folders.data
        default: return folders.box
        }
    }

    /// The one action of a need. Commands that change something ask first (`pendingNeed`).
    func perform(_ need: SpotNeed, confirmed: Bool = false) async {
        let action = need.action
        if let command = action.command {
            if action.confirm != nil && !confirmed { pendingNeed = need; return }
            await act(command, success: "\(action.label): done.")
        } else if let page = action.page, let target = SpotAppPage(rawValue: page) {
            if let batch = action.batch,
               let owner = snapshot?.jobs.first(where: { $0.parts.contains { $0.batchID == batch } }) {
                selectJob(owner.id)
                selectedBatchID = batch
                batchDetail = nil
                // rows that could not be judged: the round that fits is over the rows without a decision
                if need.key.hasPrefix("failed:") { roundSelector = "unfinished" }
            }
            navigate(to: target)
        } else if let folder = action.folder, let path = folderPath(folder) {
            openFolder(path)
        }
    }

    /// Pause or resume one language; the others go on. Asks first (`pendingLanguage`).
    func toggleLanguage(_ language: SpotLanguage, confirmed: Bool = false) async {
        guard confirmed else { pendingLanguage = language; return }
        if language.paused == true {
            await act(["resume", "--language", language.code], success: "\(language.name) resumed.")
        } else {
            await act(["pause", "--language", language.code, "--reason", "paused in the app by the owner"],
                      success: "\(language.name) paused after the row in progress. The other languages go on.")
        }
    }
}

// MARK: - Queue: the owner's order

extension SpotCoreService {
    /// Before every other job, after the round in work. Logged; Up, Down or Normal undo it.
    func runNext(_ job: SpotQueueJob) async {
        await act(["run-next", job.job, "--reason", "from the app's Queue page"],
                  success: "\(job.name) goes next, after the group in work.")
    }

    /// One step of priority: a job goes before every job of lower priority.
    func changePriority(_ job: SpotQueueJob, by step: Int) async {
        let value = job.priority + step
        await act(["priority", job.job, String(value), "--reason", "from the app's Queue page"],
                  success: "\(job.name): priority \(value).")
    }

    func normalPriority(_ job: SpotQueueJob) async {
        await act(["priority", job.job, "0", "--reason", "back to normal from the app's Queue page"],
                  success: "\(job.name): normal priority.")
    }

    /// Pause or resume one job; the other jobs go on. Asks first (`pendingJob`).
    func toggleJob(_ job: SpotQueueJob, confirmed: Bool = false) async {
        guard confirmed else { pendingJob = job; return }
        if job.paused != nil {
            await act(["resume", "--job", job.job], success: "\(job.name) goes on in its place in the order.")
        } else {
            await act(["pause", "--job", job.job, "--reason", "paused in the app by the owner"],
                      success: "\(job.name) paused after the row in progress. The other jobs go on.")
        }
    }

    /// How many turns each language gets; all at one means strict turns.
    func setShare(_ code: String, turns: Int) async {
        var share = snapshot?.next?.share ?? [:]
        share[code] = turns
        let pairs = share.filter { $0.value > 1 }.sorted { $0.key < $1.key }.map { "\($0.key)=\($0.value)" }
        await act(pairs.isEmpty ? ["share", "--clear"] : ["share"] + pairs,
                  success: pairs.isEmpty ? "The languages take strict turns." : "Language share: \(pairs.joined(separator: ", ")).")
    }
}


// MARK: - Training loop (5.3-5.6): candidate, marks, test, promote, rollback

extension SpotCoreService {
    var activeTrainingLanguage: String {
        if !trainingLanguage.isEmpty { return trainingLanguage }
        if let first = referenceSets?.sets.first?.language { return first }
        if let running = snapshot?.languages.first(where: { !($0.paused ?? false) })?.code { return running }
        return snapshot?.languages.first?.code ?? "hu"
    }

    var languageReferenceSets: [SpotReferenceSet] {
        let code = activeTrainingLanguage
        return (referenceSets?.sets ?? []).filter { $0.language == code }
    }

    var selectedCandidateNoteFile: SpotNoteFile? {
        candidateState?.candidate?.files.first { $0.path == selectedCandidateFile }
            ?? candidateState?.candidate?.files.first
    }

    var candidateDraftDirty: Bool {
        guard let file = selectedCandidateNoteFile else { return false }
        return candidateDraftText != file.content
    }

    func selectTrainingLanguage(_ code: String) async {
        trainingLanguage = code
        candidateFromVersion = "live"
        selectedCandidateFile = ""
        candidateDraftText = ""
        draftResult = nil
        loopMessage = ""
        await loadCandidateState()
        await loadLessons()
    }

    func selectCandidateFile(_ path: String) {
        selectedCandidateFile = path
        if let file = candidateState?.candidate?.files.first(where: { $0.path == path }) {
            candidateDraftText = file.content
        }
    }

    func loadCandidateState(settle: Bool = false) async {
        let code = activeTrainingLanguage
        guard !code.isEmpty else { return }
        if trainingLanguage.isEmpty { trainingLanguage = code }
        loadingCandidate = true
        defer { loadingCandidate = false }
        var args = ["candidate", "show", code, "--json"]
        if settle { args.insert("--settle", at: 3) }
        let (value, problem) = await read(SpotCandidateState.self, args)
        if let value {
            let prevFile = selectedCandidateFile
            let wasDirty = candidateDraftDirty
            candidateState = value
            if let files = value.candidate?.files, !files.isEmpty {
                let target = files.first { $0.path == prevFile } ?? files[0]
                selectedCandidateFile = target.path
                if !wasDirty || prevFile != target.path {
                    candidateDraftText = target.content
                }
            } else {
                selectedCandidateFile = ""
                candidateDraftText = ""
            }
            if !languageReferenceSets.contains(where: { $0.name == testReference }) {
                testReference = languageReferenceSets.first?.name ?? ""
            }
            if settle {
                loopMessage = value.decision.map { "Decision checked: \($0.summary)" } ?? "Checked."
                loopIsError = false
                await refreshRuntimeSnapshot()
            }
        } else {
            loopMessage = problem
            loopIsError = true
        }
    }

    func createCandidate() async {
        let code = activeTrainingLanguage
        busy = true
        defer { busy = false }
        var args = ["candidate", "new", code, "--json"]
        if !candidateFromVersion.isEmpty && candidateFromVersion != "live" {
            args += ["--from", candidateFromVersion]
        }
        let result = await checker(args)
        if result.status == 0 {
            loopMessage = "New candidate created from \(candidateFromVersion). Edit its notes below."
            loopIsError = false
            await loadCandidateState()
            await refreshRuntimeSnapshot()
        } else {
            loopMessage = String(result.error.suffix(400))
            loopIsError = true
        }
    }

    func saveCandidateFile() async {
        guard let file = selectedCandidateNoteFile else { return }
        let code = activeTrainingLanguage
        busy = true
        defer { busy = false }
        let temp = FileManager.default.temporaryDirectory.appendingPathComponent("spot-note-\(UUID().uuidString).txt")
        do {
            try candidateDraftText.write(to: temp, atomically: true, encoding: .utf8)
        } catch {
            loopMessage = "Could not stage note edit: \(error.localizedDescription)"
            loopIsError = true
            return
        }
        defer { try? FileManager.default.removeItem(at: temp) }
        let result = await checker(["candidate", "edit", code, "--file", file.path, "--content-file", temp.path, "--json"])
        if result.status == 0 {
            loopMessage = "Saved \(file.path). Version updated in the training log."
            loopIsError = false
            await loadCandidateState()
            await refreshRuntimeSnapshot()
        } else {
            loopMessage = String(result.error.suffix(400))
            loopIsError = true
        }
    }

    func dropCandidate() async {
        let code = activeTrainingLanguage
        let reason = dropReason.trimmingCharacters(in: .whitespacesAndNewlines)
        busy = true
        defer { busy = false }
        let result = await checker(["candidate", "drop", code, "--reason",
                                    reason.isEmpty ? "dropped in the app by the owner" : reason, "--json"])
        if result.status == 0 {
            dropReason = ""
            loopMessage = "Candidate dropped (its note files remain on disk)."
            loopIsError = false
            await loadCandidateState()
            await refreshRuntimeSnapshot()
        } else {
            loopMessage = String(result.error.suffix(400))
            loopIsError = true
        }
    }

    func saveNoise() async {
        let code = activeTrainingLanguage
        let c = noiseChanged.trimmingCharacters(in: .whitespaces)
        let t = noiseTotal.trimmingCharacters(in: .whitespaces)
        guard !c.isEmpty, !t.isEmpty else {
            loopMessage = "Enter both changed posts and total posts."
            loopIsError = true
            return
        }
        busy = true
        defer { busy = false }
        var args = ["noise", code, c, t, "--json"]
        let note = noiseNote.trimmingCharacters(in: .whitespacesAndNewlines)
        if !note.isEmpty { args += ["--note", note] }
        let result = await checker(args)
        if result.status == 0 {
            noiseChanged = ""
            noiseTotal = ""
            noiseNote = ""
            loopMessage = "Noise level saved to the training log."
            loopIsError = false
            await loadCandidateState()
            await refreshRuntimeSnapshot()
        } else {
            loopMessage = String(result.error.suffix(400))
            loopIsError = true
        }
    }

    func startCandidateTest() async {
        let code = activeTrainingLanguage
        guard !testReference.isEmpty else {
            loopMessage = "Choose a reference set first."
            loopIsError = true
            return
        }
        busy = true
        defer { busy = false }
        var args = ["test", code, "--reference", testReference, "--part", testPart, "--json"]
        if !testWithBaseline { args.append("--no-baseline") }
        let result = await checker(args)
        if result.status == 0 {
            loopMessage = "Test queued against '\(testReference)' with pass marks logged first. It runs before normal work."
            loopIsError = false
            await loadCandidateState()
            await refreshRuntimeSnapshot()
        } else {
            loopMessage = String(result.error.suffix(400))
            loopIsError = true
        }
    }

    func promoteCandidate() async {
        let code = activeTrainingLanguage
        let reason = promoteReason.trimmingCharacters(in: .whitespacesAndNewlines)
        let finalReason = reason.isEmpty ? "promoted in the app by the owner" : reason
        busy = true
        defer { busy = false }
        var args = ["promote", code, "--reason", finalReason, "--json"]
        if promoteRejudgeDone { args.append("--rejudge-done") }
        if promoteOverride { args.append("--override") }
        let result = await checker(args)
        if result.status == 0 {
            promoteReason = ""
            promoteOverride = false
            loopMessage = "Candidate promoted to live. Open rounds are re-planned with the new version."
            loopIsError = false
            await loadCandidateState()
            await loadReferences()
            await refreshRuntimeSnapshot()
        } else {
            loopMessage = String(result.error.suffix(400))
            loopIsError = true
        }
    }

    func rollbackTo(_ entry: SpotHistoryEntry) async {
        let code = activeTrainingLanguage
        let reason = rollbackReason.trimmingCharacters(in: .whitespacesAndNewlines)
        let finalReason = reason.isEmpty ? "rolled back in the app by the owner" : reason
        busy = true
        defer { busy = false }
        var args = ["rollback", code, "--to", entry.version, "--reason", finalReason, "--json"]
        if rollbackRejudgeDone { args.append("--rejudge-done") }
        let result = await checker(args)
        if result.status == 0 {
            pendingRollback = nil
            rollbackReason = ""
            loopMessage = "Rolled back to \(SpotFormat.shortVersion(entry.version))."
            loopIsError = false
            await loadCandidateState()
            await loadReferences()
            await refreshRuntimeSnapshot()
        } else {
            loopMessage = String(result.error.suffix(400))
            loopIsError = true
        }
    }
}


// MARK: - Outputs & Deliveries (Phase 4)

extension SpotCoreService {
    func loadDeliveries(backfill: Bool = false) async {
        loadingDeliveries = true
        defer { loadingDeliveries = false }
        var args = ["deliveries", "--json"]
        if backfill { args.insert("--backfill", at: 1) }
        let (value, problem) = await read(SpotDeliveriesResponse.self, args)
        if let value {
            deliveries = value.deliveries
            if backfill {
                outputsMessage = "Scanned box/client folder; \(value.deliveries.count) package(s) registered."
                outputsIsError = false
            }
            if packageJobID.isEmpty, let first = snapshot?.jobs.first {
                selectPackageJob(first.id)
            }
        } else {
            outputsMessage = problem
            outputsIsError = true
        }
    }

    func selectPackageJob(_ id: String) {
        packageJobID = id
        if let job = snapshot?.jobs.first(where: { $0.id == id }),
           let lang = snapshot?.languages.first(where: { $0.code == job.language }) {
            packageKind = (lang.released == true) ? "delivery" : "experts-check"
        }
    }

    func buildPackage() async {
        let jobID = packageJobID.isEmpty ? (activeJob?.id ?? "") : packageJobID
        guard !jobID.isEmpty else {
            outputsMessage = "Choose a job first."
            outputsIsError = true
            return
        }
        busy = true
        defer { busy = false }
        var args = ["package", jobID, "--rows", packageRows.trimmingCharacters(in: .whitespaces).isEmpty ? "all" : packageRows.trimmingCharacters(in: .whitespaces),
                    "--kind", packageKind, "--json"]
        let name = packageName.trimmingCharacters(in: .whitespacesAndNewlines)
        let recipient = packageRecipient.trimmingCharacters(in: .whitespacesAndNewlines)
        let note = packageNote.trimmingCharacters(in: .whitespacesAndNewlines)
        if !name.isEmpty { args += ["--name", name] }
        if !recipient.isEmpty { args += ["--recipient", recipient] }
        if !note.isEmpty { args += ["--note", note] }
        let (value, problem) = await read(SpotDelivery.self, args)
        if let value {
            packageName = ""
            packageNote = ""
            outputsMessage = "Built package '\(value.packageID)' (\(SpotFormat.int(value.rowCount)) rows, SHA-256 \(value.dataSHA256.prefix(12))…)."
            outputsIsError = false
            await loadDeliveries()
            await refreshRuntimeSnapshot()
        } else {
            outputsMessage = problem
            outputsIsError = true
        }
    }

    func markPackageSent(_ pkg: SpotDelivery) async {
        busy = true
        defer { busy = false }
        var args = ["sent", pkg.packageID, "--json"]
        let recipient = sendRecipient.trimmingCharacters(in: .whitespacesAndNewlines)
        let note = sendNote.trimmingCharacters(in: .whitespacesAndNewlines)
        if !recipient.isEmpty { args += ["--recipient", recipient] }
        if !note.isEmpty { args += ["--note", note] }
        let (value, problem) = await read(SpotDelivery.self, args)
        if let value {
            pendingSendPackage = nil
            sendRecipient = ""
            sendNote = ""
            outputsMessage = "Marked '\(value.packageID)' as sent."
            outputsIsError = false
            await loadDeliveries()
            await refreshRuntimeSnapshot()
        } else {
            outputsMessage = problem
            outputsIsError = true
        }
    }
}


// MARK: - Sources & Languages (Phase 3)

extension SpotCoreService {
    func chooseSourceFile() async {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = UTType(filenameExtension: "xlsx").map { [$0] } ?? []
        panel.allowsMultipleSelection = false
        panel.message = "Choose a sheet (.xlsx) to inspect before intake"
        guard panel.runModal() == .OK, let file = panel.url else { return }
        sourceFile = file
        sourceInspect = nil
        sourceMessage = ""
        await inspectChosenSource()
    }

    func inspectChosenSource() async {
        guard let file = sourceFile else { return }
        inspectingSource = true
        defer { inspectingSource = false }
        let (value, problem) = await read(SpotInspectResult.self, ["inspect", file.path, "--json"])
        if let value {
            sourceInspect = value
            sourceMessage = ""
            sourceIsError = false
            // If the guessed language matches an installed language pack, select it automatically
            if let guessed = value.languageGuess.code,
               snapshot?.languages.contains(where: { $0.code == guessed }) == true {
                uploadLanguage = guessed
            }
        } else {
            sourceInspect = nil
            sourceMessage = problem
            sourceIsError = true
        }
    }

    func confirmIngestSource() async {
        guard let file = sourceFile else { return }
        guard !uploadLanguage.isEmpty else {
            sourceMessage = "Choose a language first."
            sourceIsError = true
            return
        }
        busy = true
        defer { busy = false }
        UserDefaults.standard.set(uploadLanguage, forKey: "spot.intake.language")
        var args = ["ingest", file.path, "--language", uploadLanguage, "--kind", sourceKind, "--json"]
        let country = sourceCountry.trimmingCharacters(in: .whitespacesAndNewlines)
        let sender = sourceSender.trimmingCharacters(in: .whitespacesAndNewlines)
        let purpose = sourcePurpose.trimmingCharacters(in: .whitespacesAndNewlines)
        if !country.isEmpty { args += ["--country", country] }
        if !sender.isEmpty { args += ["--sender", sender] }
        if !purpose.isEmpty { args += ["--purpose", purpose] }
        let (value, problem) = await read(SpotIngestResult.self, args)
        if let value {
            sourceFile = nil
            sourceInspect = nil
            sourcePurpose = ""
            sourceMessage = "Received '\(value.source.fileName)': \(SpotFormat.int(value.source.rowCount)) rows, "
                + (value.mode == "split" ? "split into \(value.groups) groups of 500 (job \(value.jobID))." : "queued in inbox.")
            sourceIsError = false
            await loadSources()
            await refreshRuntimeSnapshot()
        } else {
            sourceMessage = problem
            sourceIsError = true
        }
    }

    func loadSources() async {
        loadingSources = true
        defer { loadingSources = false }
        let (value, problem) = await read(SpotSourcesResponse.self, ["sources", "--json"])
        if let value {
            sourcesList = value.sources
        } else {
            sourceMessage = problem
            sourceIsError = true
        }
    }

    func loadLanguagesOverview() async {
        loadingLanguages = true
        defer { loadingLanguages = false }
        let (value, problem) = await read(SpotLanguagesResponse.self, ["languages", "--json"])
        if let value {
            languagesOverview = value.languages
            languagesMessage = ""
        } else {
            languagesMessage = problem
        }
    }

    func openTrainingForLanguage(_ code: String) {
        trainingLanguage = code
        trainingTab = "loop"
        navigate(to: .training)
        Task { await loadCandidateState() }
    }
}


// MARK: - Lessons, local draft & filterable Training Log (steps 5.7-5.8)

extension SpotCoreService {
    func loadLessons() async {
        let code = activeTrainingLanguage
        loadingLessons = true
        defer { loadingLessons = false }
        var args = ["lessons", "--json"]
        if !code.isEmpty { args += ["--language", code] }
        let (value, _) = await read(SpotLessonsResponse.self, args)
        if let value { lessonsList = value.lessons }
    }

    func suggestCandidateLines() async {
        let code = activeTrainingLanguage
        let ref = testReference.isEmpty ? (languageReferenceSets.first?.name ?? "") : testReference
        guard !ref.isEmpty else {
            loopMessage = "Import or choose a reference set before asking for line suggestions."
            loopIsError = true
            return
        }
        draftingSuggestions = true
        defer { draftingSuggestions = false }
        var args = ["candidate", "draft", code, "--reference", ref, "--json"]
        if let file = selectedCandidateNoteFile?.path, !file.isEmpty {
            args += ["--file", file]
        }
        let (value, problem) = await read(SpotDraftResult.self, args)
        if let value {
            draftResult = value
            loopMessage = "Local model (\(value.model)) suggested \(value.suggestions.count) line(s) in "
                + "\(String(format: "%.1f", value.seconds)) s. Nothing was saved automatically."
            loopIsError = false
            await refreshRuntimeSnapshot()
        } else {
            loopMessage = problem
            loopIsError = true
        }
    }

    func appendSuggestion(_ item: SpotDraftSuggestion) {
        if let match = candidateState?.candidate?.files.first(where: { $0.path == item.file }) {
            selectCandidateFile(match.path)
        }
        let trimmed = candidateDraftText.trimmingCharacters(in: .whitespacesAndNewlines)
        candidateDraftText = trimmed.isEmpty ? item.proposedLine + "\n" : trimmed + "\n" + item.proposedLine + "\n"
        showCandidateDiff = false
        loopMessage = "Suggestion appended to the editor draft. Review it and click 'Save Notes' to keep it."
        loopIsError = false
    }

    func loadJournal() async {
        loadingJournal = true
        defer { loadingJournal = false }
        var args = ["journal", "--json", "--with-facets", "--limit", "\(journalLimit)"]
        if !journalKind.isEmpty { args += ["--kind", journalKind] }
        if !journalLanguage.isEmpty { args += ["--language", journalLanguage] }
        if !journalVersion.isEmpty { args += ["--version", journalVersion] }
        if !journalActor.isEmpty { args += ["--by-actor", journalActor] }
        let search = journalSearch.trimmingCharacters(in: .whitespacesAndNewlines)
        if !search.isEmpty { args += ["--search", search] }
        let (value, problem) = await read(SpotJournalPage.self, args)
        if let value {
            journalPage = value
            journalMessage = ""
        } else {
            journalMessage = problem
        }
    }

    func clearJournalFilters() async {
        journalKind = ""
        journalLanguage = ""
        journalVersion = ""
        journalActor = ""
        journalSearch = ""
        await loadJournal()
    }

    func toggleJournalDetail(_ id: Int) {
        if expandedJournalIDs.contains(id) {
            expandedJournalIDs.remove(id)
        } else {
            expandedJournalIDs.insert(id)
        }
    }
}


// MARK: - Sovereignty, Settings & Backups (Phase 6)

extension SpotCoreService {
    func chooseRepoFolder() async {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.allowsMultipleSelection = false
        panel.message = "Choose the {spot} project folder (contains checker/ and .venv/)"
        guard panel.runModal() == .OK, let dir = panel.url else { return }
        await saveRepoPath(dir.path)
    }

    func saveRepoPath(_ path: String) async {
        let trimmed = path.trimmingCharacters(in: .whitespacesAndNewlines)
        guard FileManager.default.fileExists(atPath: trimmed + "/checker/__init__.py") else {
            settingsMessage = "'\(trimmed)' does not look like a {spot} checkout (checker/__init__.py not found)."
            settingsIsError = true
            return
        }
        do {
            try FileManager.default.createDirectory(at: Self.appConfigURL.deletingLastPathComponent(),
                                                    withIntermediateDirectories: true)
            let data = try JSONSerialization.data(withJSONObject: ["repo_path": trimmed], options: [.prettyPrinted])
            try data.write(to: Self.appConfigURL, options: .atomic)
            repoPath = trimmed
            settingsMessage = "Project path saved to \(Self.appConfigURL.path). Moving the checkout no longer needs a rebuild."
            settingsIsError = false
            await refreshRuntimeSnapshot()
        } catch {
            settingsMessage = "Could not save settings file: \(error.localizedDescription)"
            settingsIsError = true
        }
    }

    func resetRepoPath() async {
        try? FileManager.default.removeItem(at: Self.appConfigURL)
        repoPath = Self.bundledRepoPath
        settingsMessage = "Reset to bundled project path (\(repoPath))."
        settingsIsError = false
        await refreshRuntimeSnapshot()
    }

    func runDatabaseBackup() async {
        busy = true
        defer { busy = false }
        let result = await checker(["backup"])
        if result.status == 0 {
            let line = String(decoding: result.output, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
            settingsMessage = line.isEmpty ? "Database backup saved." : line
            settingsIsError = false
            await refreshRuntimeSnapshot()
        } else {
            settingsMessage = String(result.error.suffix(400))
            settingsIsError = true
        }
    }

    func runExportKnowledge() async {
        busy = true
        defer { busy = false }
        let result = await checker(["export-knowledge"])
        if result.status == 0 {
            let line = String(decoding: result.output, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
            settingsMessage = line.isEmpty ? "Knowledge archive exported." : line
            settingsIsError = false
            await refreshRuntimeSnapshot()
        } else {
            settingsMessage = String(result.error.suffix(400))
            settingsIsError = true
        }
    }
}
