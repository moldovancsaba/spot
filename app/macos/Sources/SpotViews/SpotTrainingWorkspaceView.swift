import SwiftUI

/// Training workspace:
/// - Loop (steps 5.3-5.6): candidate authoring with diff to live, pass marks & one-click test,
///   automatic pass/fail decision, owner-only promote and rollback.
/// - Answers & Errors (steps 5.1-5.2): import returned expert sheets, reference sets with the held-out
///   rule enforced by code, and side-by-side error browser.
struct SpotTrainingWorkspaceView: View {
    @ObservedObject var service: SpotCoreService

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            topBar
                .padding(.horizontal, 16)
                .padding(.top, 14)
                .padding(.bottom, 10)
            Divider()
            if service.trainingTab == "loop" {
                loopWorkspace
            } else if service.trainingTab == "log" {
                journalWorkspace
            } else {
                errorsWorkspace
            }
        }
        .frame(maxHeight: .infinity, alignment: .top)
        .task {
            if service.referenceSets == nil { await service.loadReferences() }
            if service.candidateState == nil { await service.loadCandidateState() }
            if service.lessonsList == nil { await service.loadLessons() }
            if service.journalPage == nil { await service.loadJournal() }
        }
        .task(id: "\(service.errorReference)|\(service.errorVersion)") {
            if service.trainingTab == "errors" && service.errorPart == "practice" {
                await service.loadErrors()
            }
        }
        .confirmationDialog("Open the held-out part?", isPresented: $service.confirmHeldOut) {
            Button("Open it: it becomes practice", role: .destructive) { Task { await service.loadErrors() } }
            Button("Cancel", role: .cancel) {}
        } message: {
            Text("The held-out part of '\(service.errorReference)' has not been looked at, so it can still decide "
                 + "one candidate fairly. Once its errors are seen it is practice for good, and the training log says so.")
        }
        .confirmationDialog("Drop the active candidate?", isPresented: $service.confirmDropCandidate) {
            Button("Drop Candidate", role: .destructive) { Task { await service.dropCandidate() } }
            Button("Cancel", role: .cancel) {}
        } message: {
            Text("Removes \(service.candidateState?.candidate?.version ?? "the candidate") from the language pack and "
                 + "retires any pending test rounds. Its note files remain on disk.")
        }
        .confirmationDialog(service.promoteOverride ? "Promote with owner override?" : "Promote candidate to live?",
                            isPresented: $service.confirmPromote) {
            Button(service.promoteOverride ? "Promote (Override)" : "Promote to Live", role: .destructive) {
                Task { await service.promoteCandidate() }
            }
            Button("Cancel", role: .cancel) { service.promoteOverride = false }
        } message: {
            Text(promoteConfirmMessage)
        }
        .confirmationDialog("Roll back to a previous version?",
                            isPresented: Binding(get: { service.pendingRollback != nil },
                                                 set: { if !$0 { service.pendingRollback = nil } })) {
            if let entry = service.pendingRollback {
                Button("Roll Back to \(SpotFormat.shortVersion(entry.version))", role: .destructive) {
                    Task { await service.rollbackTo(entry) }
                }
            }
            Button("Cancel", role: .cancel) { service.pendingRollback = nil }
        } message: {
            if let entry = service.pendingRollback {
                Text("Makes \(entry.version) the live version for \(service.candidateState?.name ?? service.activeTrainingLanguage). "
                     + "Unfinished normal rounds of the current version are retired and planned again"
                     + (service.rollbackRejudgeDone ? ", and finished job groups are judged again in file order." : ".")
                     + " History stays append-only and this rollback is logged.")
            }
        }
    }

    private var promoteConfirmMessage: String {
        let cand = service.candidateState?.candidate?.version ?? "candidate"
        let live = service.candidateState?.live.version ?? "live"
        let rejudge = service.promoteRejudgeDone ? " Finished job groups will also be judged again in file order." : ""
        let over = service.promoteOverride ? " Owner override: no passing structured decision exists for this version." : ""
        return "\(cand) will replace \(live) in live.\(rejudge)\(over) Logged in the training log."
    }

    private var topBar: some View {
        HStack(spacing: 16) {
            VStack(alignment: .leading, spacing: 2) {
                Text("Training").font(.largeTitle).bold()
                Text("Author candidates, test against reference sets, inspect marks, promote or roll back.")
                    .foregroundStyle(.secondary)
            }
            Spacer()
            Picker("Section", selection: $service.trainingTab) {
                Text("Candidate & Loop").tag("loop")
                Text("Answers & Errors").tag("errors")
                Text("Training Log").tag("log")
            }
            .pickerStyle(.segmented)
            .frame(width: 390)
            Button("Refresh") {
                Task {
                    await service.loadReferences()
                    await service.loadCandidateState()
                    await service.loadLessons()
                    await service.loadJournal()
                }
            }
            .disabled(service.busy)
        }
    }

    // MARK: - Loop workspace (steps 5.3-5.6)

    private var loopWorkspace: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                languageBar
                if !service.loopMessage.isEmpty {
                    Text(service.loopMessage)
                        .font(.callout)
                        .foregroundStyle(service.loopIsError ? Color.orange : Color.green)
                        .textSelection(.enabled)
                }
                if let state = service.candidateState {
                    candidateBox(state)
                    testAndMarksBox(state)
                    promoteAndRollbackBox(state)
                    lessonsBox
                } else {
                    Text(service.loadingCandidate ? "Loading training loop state…" : "Choose a language.")
                        .foregroundStyle(.secondary)
                }
            }
            .padding(16)
        }
    }

    private var languageBar: some View {
        GroupBox("Language & noise baseline") {
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 14) {
                    Picker("Language", selection: Binding(
                        get: { service.activeTrainingLanguage },
                        set: { code in Task { await service.selectTrainingLanguage(code) } }
                    )) {
                        ForEach(service.snapshot?.languages ?? []) { lang in
                            Text("\(lang.name) (\(lang.code))").tag(lang.code)
                        }
                    }
                    .frame(width: 220)
                    if let state = service.candidateState {
                        Text("Live: \(state.live.version)")
                            .font(.headline)
                            .textSelection(.enabled)
                        Text(state.released ? "Released (\(state.releaseBasis ?? "yes"))" : "Not released")
                            .font(.caption)
                            .padding(.horizontal, 8).padding(.vertical, 3)
                            .background((state.released ? Color.green : Color.orange).opacity(0.15), in: Capsule())
                        Spacer()
                        if let noise = state.noise {
                            Text("Noise: \(noise.changed)/\(noise.total) (\(String(format: "%.1f%%", noise.rate * 100)))")
                                .font(.callout)
                                .foregroundStyle(.secondary)
                        } else {
                            Text("Noise: not measured yet (default 2.4%)")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                    }
                }
                HStack(spacing: 8) {
                    Text("Record repeat-run noise:").font(.caption).foregroundStyle(.secondary)
                    TextField("changed", text: $service.noiseChanged).frame(width: 72)
                    Text("of").font(.caption).foregroundStyle(.secondary)
                    TextField("total", text: $service.noiseTotal).frame(width: 72)
                    TextField("note (optional)", text: $service.noiseNote)
                    Button("Save Noise") { Task { await service.saveNoise() } }
                        .disabled(service.busy)
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    // MARK: - 5.4 Candidate authoring & diff

    private func candidateBox(_ state: SpotCandidateState) -> some View {
        GroupBox("1. Candidate notes") {
            VStack(alignment: .leading, spacing: 10) {
                if let cand = state.candidate {
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text("Candidate: \(cand.version) (\(cand.notesLabel))")
                                .font(.headline)
                                .textSelection(.enabled)
                            Text(cand.sameAsLive
                                 ? "Identical to live. Edit the notes below before testing."
                                 : "Modified from live (\(state.live.version)).")
                                .font(.caption)
                                .foregroundStyle(cand.sameAsLive ? .orange : .secondary)
                        }
                        Spacer()
                        if !cand.activeRounds.isEmpty {
                            Text("Test round open: editing locked")
                                .font(.caption)
                                .padding(.horizontal, 8).padding(.vertical, 3)
                                .background(Color.teal.opacity(0.15), in: Capsule())
                        }
                        Toggle("Show diff vs live", isOn: $service.showCandidateDiff)
                            .toggleStyle(.switch)
                        Button("Drop Candidate…", role: .destructive) { service.confirmDropCandidate = true }
                            .disabled(service.busy || cand.activeRounds.contains { $0.status == "running" })
                    }

                    if cand.files.count > 1 {
                        Picker("Note file", selection: Binding(
                            get: { service.selectedCandidateNoteFile?.path ?? "" },
                            set: { service.selectCandidateFile($0) }
                        )) {
                            ForEach(cand.files) { file in
                                Text("\(file.path) (\(file.words) words)").tag(file.path)
                            }
                        }
                        .pickerStyle(.segmented)
                    } else if let only = cand.files.first {
                        Text("\(only.path) · \(only.lines) lines · \(only.words) words")
                            .font(.caption).foregroundStyle(.secondary)
                    }

                    if let file = service.selectedCandidateNoteFile {
                        if service.showCandidateDiff {
                            diffView(file.diff ?? [])
                        } else {
                            TextEditor(text: $service.candidateDraftText)
                                .font(.system(.body, design: .monospaced))
                                .frame(minHeight: 220, maxHeight: 340)
                                .overlay(RoundedRectangle(cornerRadius: 6).stroke(Color.secondary.opacity(0.3)))
                                .disabled(!state.canEdit)
                            HStack {
                                Button("Save Notes") { Task { await service.saveCandidateFile() } }
                                    .buttonStyle(.borderedProminent)
                                    .disabled(service.busy || !state.canEdit || !service.candidateDraftDirty)
                                Button(service.draftingSuggestions ? "Suggesting (Local AI)…" : "Suggest Lines (Local AI)") {
                                    Task { await service.suggestCandidateLines() }
                                }
                                .disabled(service.busy || service.draftingSuggestions || !state.canEdit
                                          || service.languageReferenceSets.isEmpty)
                                if service.candidateDraftDirty {
                                    Button("Revert Unsaved") { service.candidateDraftText = file.content }
                                        .disabled(service.busy)
                                    Text("Unsaved changes").font(.caption).foregroundStyle(.orange)
                                } else {
                                    Text("Saved. Each edit updates the candidate version and writes to the training log.")
                                        .font(.caption).foregroundStyle(.secondary)
                                }
                            }
                        }
                        if let draft = service.draftResult, draft.language == state.language {
                            suggestionsPanel(draft, canEdit: state.canEdit)
                        }
                    }
                } else {
                    Text("No active candidate for \(state.name). Branch one from the live version or from history — "
                         + "live notes are never modified directly.")
                        .font(.callout).foregroundStyle(.secondary)
                    HStack {
                        Picker("Branch from", selection: $service.candidateFromVersion) {
                            Text("Live (\(SpotFormat.shortVersion(state.live.version)))").tag("live")
                            ForEach(state.history) { h in
                                Text("\(SpotFormat.shortVersion(h.version)) (\(h.until ?? ""))").tag(h.version)
                            }
                        }
                        .frame(width: 300)
                        Button("New Candidate") { Task { await service.createCandidate() } }
                            .buttonStyle(.borderedProminent)
                            .disabled(service.busy)
                    }
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    @ViewBuilder
    private func diffView(_ lines: [String]) -> some View {
        if lines.isEmpty {
            Text("No differences from the live note file yet.")
                .font(.callout).foregroundStyle(.secondary)
                .padding(12)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Color.secondary.opacity(0.08), in: RoundedRectangle(cornerRadius: 6))
        } else {
            ScrollView([.vertical, .horizontal]) {
                VStack(alignment: .leading, spacing: 2) {
                    ForEach(Array(lines.enumerated()), id: \.offset) { _, line in
                        Text(line)
                            .font(.system(.caption, design: .monospaced))
                            .foregroundStyle(diffColor(line))
                            .textSelection(.enabled)
                    }
                }
                .padding(8)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .frame(minHeight: 160, maxHeight: 320)
            .background(Color.secondary.opacity(0.08), in: RoundedRectangle(cornerRadius: 6))
        }
    }

    private func diffColor(_ line: String) -> Color {
        if line.hasPrefix("+") && !line.hasPrefix("+++") { return .green }
        if line.hasPrefix("-") && !line.hasPrefix("---") { return .red }
        if line.hasPrefix("@@") { return .teal }
        return .primary
    }

    // MARK: - 5.3 + 5.5 One-click test, marks & decision

    private func testAndMarksBox(_ state: SpotCandidateState) -> some View {
        GroupBox("2. Test candidate, pass marks & decision") {
            VStack(alignment: .leading, spacing: 12) {
                if let cand = state.candidate {
                    let sets = service.languageReferenceSets
                    if sets.isEmpty {
                        Text("Import a reference set for \(state.name) in Answers & Errors before testing.")
                            .foregroundStyle(.secondary)
                    } else {
                        HStack(spacing: 12) {
                            Picker("Reference set", selection: $service.testReference) {
                                ForEach(sets) { set in
                                    Text("\(set.name) (p:\(set.practice), h:\(set.heldOut)\(set.heldOutOpen ? "" : ", held-out seen"))")
                                        .tag(set.name)
                                }
                            }
                            Picker("Part", selection: $service.testPart) {
                                Text("Practice + Held out").tag("all")
                                Text("Practice only").tag("practice")
                                Text("Held out only").tag("held_out")
                            }
                            .frame(width: 190)
                        }
                        HStack(spacing: 14) {
                            Toggle("Run fresh live baseline on held-out rows", isOn: $service.testWithBaseline)
                            Spacer()
                            Button("Test Candidate") { Task { await service.startCandidateTest() } }
                                .buttonStyle(.borderedProminent)
                                .disabled(service.busy || cand.sameAsLive || !state.canEdit
                                          || service.candidateDraftDirty || service.testReference.isEmpty)
                        }
                        Text("Logs noise-aware pass marks before any result, queues test rounds ahead of normal work, "
                             + "and runs score + decide automatically when finished.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                } else {
                    Text("Create a candidate above to run a structured test.")
                        .font(.caption).foregroundStyle(.secondary)
                }

                if let plan = state.testPlan {
                    Divider()
                    HStack {
                        Text("Latest test plan: \(plan.reference) (\(plan.part), \(plan.rows) rows) · \(plan.status)")
                            .font(.headline)
                        Spacer()
                        if plan.status == "running" {
                            Button("Check / Settle Decision") {
                                Task { await service.loadCandidateState(settle: true) }
                            }
                            .disabled(service.busy)
                        }
                    }
                    ForEach(plan.roundProgress ?? []) { rp in
                        HStack {
                            Text(rp.roundID).font(.system(.caption, design: .monospaced))
                            Text(SpotFormat.shortVersion(rp.version)).font(.caption).foregroundStyle(.secondary)
                            Spacer()
                            Text("\(rp.status) · \(rp.done)/\(rp.total)"
                                 + (rp.failed > 0 ? " (\(rp.failed) failed)" : ""))
                                .font(.caption)
                                .foregroundStyle(rp.status == "complete" ? .green : .teal)
                        }
                    }
                }

                if let decision = state.decision {
                    Divider()
                    HStack {
                        Text(decision.passed ? "PASSED" : "FAILED")
                            .font(.headline)
                            .foregroundStyle(decision.passed ? .green : .red)
                        Text(decision.summary)
                            .font(.callout)
                            .textSelection(.enabled)
                    }
                    if decision.heldOutBlocked == true {
                        Text("Held-out part was already looked at, so this decision cannot pass.")
                            .font(.caption).foregroundStyle(.red)
                    }
                    ForEach(decision.results) { item in
                        HStack(alignment: .firstTextBaseline, spacing: 8) {
                            Text(item.passed ? "PASS" : "FAIL")
                                .font(.caption).bold()
                                .padding(.horizontal, 6).padding(.vertical, 2)
                                .background((item.passed ? Color.green : Color.red).opacity(0.15), in: Capsule())
                                .foregroundStyle(item.passed ? .green : .red)
                            Text("\(item.id). \(item.label)").font(.callout)
                            Spacer()
                            Text(item.detail).font(.caption).foregroundStyle(.secondary)
                        }
                    }
                } else if let marks = state.marks {
                    Divider()
                    Text("Logged pass marks (journal \(marks.id), waiting for test results):")
                        .font(.subheadline).bold()
                    ForEach(marks.rules) { rule in
                        Text("\(rule.id). \(rule.label) [\(rule.part) · \(rule.metric) \(rule.op) "
                             + (rule.compare == "baseline" ? "baseline \(String(format: "%+.4g", rule.delta ?? 0))"
                                : String(format: "%.4g", rule.target ?? 0)) + "]")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    // MARK: - 5.6 Promote & Roll back (owner only)

    private func promoteAndRollbackBox(_ state: SpotCandidateState) -> some View {
        GroupBox("3. Promote or roll back (owner only)") {
            VStack(alignment: .leading, spacing: 12) {
                if let cand = state.candidate {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Promote \(cand.version)").font(.headline)
                        TextField("Reason (logged in the training log)", text: $service.promoteReason)
                        HStack {
                            Toggle("Also re-judge finished groups in file order", isOn: $service.promoteRejudgeDone)
                            Spacer()
                            Button("Promote to Live…") {
                                service.promoteOverride = false
                                service.confirmPromote = true
                            }
                            .buttonStyle(.borderedProminent)
                            .disabled(service.busy || !state.canPromote)
                            if !state.canPromote && !cand.sameAsLive {
                                Button("Promote with Override…") {
                                    service.promoteOverride = true
                                    service.confirmPromote = true
                                }
                                .disabled(service.busy || service.promoteReason.trimmingCharacters(in: .whitespaces).isEmpty)
                            }
                        }
                        if !state.canPromote {
                            Text(state.promoteBlockedReason
                                 ?? "Promote unlocks automatically once a structured decision passes all marks on a people-judged reference set. "
                                 + "To override without passing marks, enter a reason and use Promote with Override.")
                                .font(.caption)
                                .foregroundStyle(state.promoteBlockedReason != nil ? Color.orange : Color.secondary)
                        }
                    }
                    Divider()
                }

                Text("Version history & rollback").font(.headline)
                if state.history.isEmpty {
                    Text("No previous versions in \(state.name)'s history yet.")
                        .font(.caption).foregroundStyle(.secondary)
                } else {
                    HStack {
                        TextField("Rollback reason (required)", text: $service.rollbackReason)
                        Toggle("Re-judge finished groups", isOn: $service.rollbackRejudgeDone)
                    }
                    ForEach(state.history) { entry in
                        HStack(alignment: .top) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text("\(entry.version)\(entry.notesLabel.map { " (\($0))" } ?? "")")
                                    .font(.callout).bold()
                                Text("Until \(entry.until ?? "?") · by \(entry.by ?? "?") · \(entry.reason ?? "")")
                                    .font(.caption).foregroundStyle(.secondary).lineLimit(2)
                            }
                            Spacer()
                            Button("Roll Back…") { service.pendingRollback = entry }
                                .disabled(service.busy || !entry.canRollback
                                          || entry.version == state.live.version
                                          || service.rollbackReason.trimmingCharacters(in: .whitespaces).isEmpty)
                        }
                    }
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    // MARK: - 5.7 Suggestions & Lessons

    private func suggestionsPanel(_ draft: SpotDraftResult, canEdit: Bool) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Divider()
            HStack {
                Text("LOCAL SUGGESTIONS (not applied — owner approval required)")
                    .font(.caption).bold().foregroundStyle(.teal)
                Spacer()
                Text("\(draft.model) · \(draft.errorsAnalyzed) practice errors · \(String(format: "%.1f", draft.seconds)) s")
                    .font(.caption2).foregroundStyle(.secondary)
                Button("Dismiss") { service.draftResult = nil }.buttonStyle(.link)
            }
            if !draft.summary.isEmpty {
                Text(draft.summary).font(.caption).foregroundStyle(.secondary)
            }
            ForEach(draft.suggestions) { item in
                VStack(alignment: .leading, spacing: 4) {
                    HStack {
                        Text("[\(item.action.uppercased())] \(item.file)")
                            .font(.caption).bold().foregroundStyle(.teal)
                        Spacer()
                        Button("Append to Draft") { service.appendSuggestion(item) }
                            .disabled(!canEdit || service.busy)
                    }
                    Text(item.proposedLine)
                        .font(.system(.callout, design: .monospaced))
                        .textSelection(.enabled)
                    Text("Why: \(item.why)" + (item.targetsErrors.isEmpty ? "" : " (targets: \(item.targetsErrors.joined(separator: ", ")))"))
                        .font(.caption).foregroundStyle(.secondary)
                }
                .padding(8)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Color.teal.opacity(0.08), in: RoundedRectangle(cornerRadius: 8))
            }
        }
    }

    private var lessonsBox: some View {
        GroupBox("4. Lessons learned (what helped and what hurt)") {
            VStack(alignment: .leading, spacing: 10) {
                if let list = service.lessonsList, !list.isEmpty {
                    ForEach(list) { les in
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(spacing: 8) {
                                Text(les.verdict.uppercased())
                                    .font(.caption2).bold()
                                    .padding(.horizontal, 7).padding(.vertical, 2)
                                    .background(lessonTint(les.verdict).opacity(0.16), in: Capsule())
                                    .foregroundStyle(lessonTint(les.verdict))
                                Text("\(SpotFormat.shortVersion(les.fromVersion)) → \(SpotFormat.shortVersion(les.toVersion))")
                                    .font(.callout).bold()
                                Text("fixed \(les.fixedIDs.count) · regressed \(les.regressedIDs.count) · net \(les.netDelta >= 0 ? "+\(les.netDelta)" : "\(les.netDelta)")")
                                    .font(.caption).foregroundStyle(.secondary)
                                Spacer()
                                Text(SpotFormat.date(les.createdAt)).font(.caption2).foregroundStyle(.secondary)
                            }
                            if !les.addedLines.isEmpty {
                                Text("+ " + les.addedLines.prefix(2).joined(separator: " | "))
                                    .font(.caption).foregroundStyle(.green).lineLimit(2)
                            }
                            if !les.removedLines.isEmpty {
                                Text("- " + les.removedLines.prefix(2).joined(separator: " | "))
                                    .font(.caption).foregroundStyle(.red).lineLimit(2)
                            }
                        }
                        Divider()
                    }
                } else {
                    Text(service.loadingLessons ? "Loading lessons…"
                         : "No lessons recorded yet. Completing a candidate test records which note lines fixed or regressed practice errors.")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private func lessonTint(_ verdict: String) -> Color {
        switch verdict {
        case "helped": .green
        case "hurt": .red
        case "mixed": .orange
        default: .secondary
        }
    }

    // MARK: - 5.8 Filterable Training Log

    private var journalWorkspace: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                GroupBox("Filter training log") {
                    VStack(alignment: .leading, spacing: 10) {
                        HStack(spacing: 10) {
                            Picker("Kind", selection: Binding(get: { service.journalKind }, set: { v in
                                service.journalKind = v; Task { await service.loadJournal() }
                            })) {
                                Text("All kinds").tag("")
                                ForEach(service.journalPage?.facets.kinds ?? [], id: \.self) { Text($0).tag($0) }
                            }
                            Picker("Language", selection: Binding(get: { service.journalLanguage }, set: { v in
                                service.journalLanguage = v; Task { await service.loadJournal() }
                            })) {
                                Text("All languages").tag("")
                                ForEach(service.journalPage?.facets.languages ?? [], id: \.self) { Text($0).tag($0) }
                            }
                            Picker("By", selection: Binding(get: { service.journalActor }, set: { v in
                                service.journalActor = v; Task { await service.loadJournal() }
                            })) {
                                Text("Anyone").tag("")
                                ForEach(service.journalPage?.facets.actors ?? [], id: \.self) { Text($0).tag($0) }
                            }
                            Picker("Limit", selection: Binding(get: { service.journalLimit }, set: { v in
                                service.journalLimit = v; Task { await service.loadJournal() }
                            })) {
                                Text("50").tag(50)
                                Text("100").tag(100)
                                Text("250").tag(250)
                            }
                            .frame(width: 110)
                        }
                        HStack(spacing: 10) {
                            Picker("Version", selection: Binding(get: { service.journalVersion }, set: { v in
                                service.journalVersion = v; Task { await service.loadJournal() }
                            })) {
                                Text("Any version").tag("")
                                ForEach(service.journalPage?.facets.versions ?? [], id: \.self) { v in
                                    Text(SpotFormat.shortVersion(v)).tag(v)
                                }
                            }
                            .frame(width: 220)
                            TextField("Search summaries…", text: $service.journalSearch)
                                .textFieldStyle(.roundedBorder)
                                .onSubmit { Task { await service.loadJournal() } }
                            Button("Search") { Task { await service.loadJournal() } }
                            Button("Clear") { Task { await service.clearJournalFilters() } }
                        }
                        if let page = service.journalPage {
                            Text("Showing \(page.entries.count) of \(SpotFormat.int(page.facets.total)) entries (append-only log).")
                                .font(.caption).foregroundStyle(.secondary)
                        }
                    }
                    .padding(8)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }

                if !service.journalMessage.isEmpty {
                    Text(service.journalMessage).foregroundStyle(.orange).textSelection(.enabled)
                }

                if let entries = service.journalPage?.entries, !entries.isEmpty {
                    LazyVStack(alignment: .leading, spacing: 8) {
                        ForEach(entries) { row in
                            journalRowView(row)
                        }
                    }
                } else {
                    Text(service.loadingJournal ? "Loading training log…" : "No matching entries.")
                        .foregroundStyle(.secondary)
                }
            }
            .padding(16)
        }
    }

    private func journalRowView(_ row: SpotJournalRow) -> some View {
        let expanded = service.expandedJournalIDs.contains(row.id)
        return VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text("#\(row.id)").font(.system(.caption, design: .monospaced)).foregroundStyle(.secondary)
                Text(SpotFormat.date(row.at)).font(.caption).foregroundStyle(.secondary)
                Text(row.kind)
                    .font(.caption2).bold()
                    .padding(.horizontal, 7).padding(.vertical, 2)
                    .background(journalTint(row.kind).opacity(0.16), in: Capsule())
                    .foregroundStyle(journalTint(row.kind))
                Text(row.by).font(.caption).foregroundStyle(.secondary)
                if let lang = row.language, !lang.isEmpty {
                    Text(lang).font(.caption).bold()
                }
                if let ver = row.version, !ver.isEmpty {
                    Text(SpotFormat.shortVersion(ver)).font(.system(.caption, design: .monospaced)).foregroundStyle(.teal)
                }
                Spacer()
                if let raw = row.detailsJSON, raw != "{}", !raw.isEmpty {
                    Button(expanded ? "Hide Details" : "Details") { service.toggleJournalDetail(row.id) }
                        .buttonStyle(.link)
                }
            }
            Text(row.summary).font(.callout).textSelection(.enabled)
            if expanded, let raw = row.detailsJSON {
                Text(prettyJSON(raw))
                    .font(.system(.caption2, design: .monospaced))
                    .textSelection(.enabled)
                    .padding(8)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.secondary.opacity(0.08), in: RoundedRectangle(cornerRadius: 6))
            }
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(NSColor.controlBackgroundColor), in: RoundedRectangle(cornerRadius: 10))
    }

    private func journalTint(_ kind: String) -> Color {
        switch kind {
        case "promote", "decision", "delivery_sent": .green
        case "rollback", "pause", "candidate_drop": .orange
        case "pass_marks", "score", "lesson", "candidate", "candidate_edit", "candidate_draft": .teal
        default: .secondary
        }
    }

    private func prettyJSON(_ raw: String) -> String {
        guard let data = raw.data(using: .utf8),
              let obj = try? JSONSerialization.jsonObject(with: data),
              let pretty = try? JSONSerialization.data(withJSONObject: obj, options: [.prettyPrinted, .sortedKeys]),
              let text = String(data: pretty, encoding: .utf8) else { return raw }
        return text
    }

    // MARK: - Answers & Errors workspace (steps 5.1-5.2)

    private var errorsWorkspace: some View {
        HStack(alignment: .top, spacing: 0) {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    importBox
                    setsBox
                    errorsBox
                }
                .padding(16)
            }
            .frame(minWidth: 560, maxWidth: .infinity)
            Divider()
            detail
                .frame(minWidth: 380, maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        }
        .frame(maxHeight: .infinity, alignment: .top)
    }

    // MARK: - Import

    private var importBox: some View {
        GroupBox("Import expert answers") {
            VStack(alignment: .leading, spacing: 10) {
                Text("The experts' sheet as it comes back, unedited. Every ID is checked against the job. The answers "
                     + "are kept as a reference set that is never changed, with a copy of the file.")
                    .font(.caption).foregroundStyle(.secondary)
                HStack {
                    Button("Choose Returned Sheet…") { Task { await service.chooseExpertAnswers() } }
                        .disabled(service.busy)
                    if let file = service.importFile { Text(file.lastPathComponent).lineLimit(1) }
                }
                if service.importFile != nil {
                    Picker("Job", selection: $service.importJobID) {
                        ForEach(service.snapshot?.jobs ?? []) { job in
                            Text("\(job.name) (\(job.language))").tag(job.id)
                        }
                    }
                    HStack {
                        TextField("Name (default experts-LANGUAGE-DATE)", text: $service.importName)
                        Button("Check Again") { Task { await service.checkImport() } }.disabled(service.busy)
                    }
                }
                if let result = service.importResult { importSummary(result) }
                if !service.importMessage.isEmpty {
                    Text(service.importMessage)
                        .font(.callout)
                        .foregroundStyle(service.importResult?.stored == true ? Color.green : Color.orange)
                        .textSelection(.enabled)
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    @ViewBuilder
    private func importSummary(_ r: SpotImportResult) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text("\(r.stored ? "Stored" : "Checked, not stored yet"): '\(r.name)' from tab '\(r.worksheet)', \(r.jobName)")
                .font(.headline)
            Text("\(SpotFormat.int(r.posts)) posts judged by \(r.judgedBy) · practice \(SpotFormat.int(r.parts["practice"] ?? 0)) · "
                 + "held out \(SpotFormat.int(r.parts["held_out"] ?? 0)) · left blank \(SpotFormat.int(r.leftBlank)) · "
                 + "cannot decide \(SpotFormat.int(r.cannotDecide))")
            if r.alreadyPractice > 0 {
                Text("\(SpotFormat.int(r.alreadyPractice)) posts were already practice in earlier sets, so they stay practice.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            if r.blankWithNote > 0 {
                Text("\(SpotFormat.int(r.blankWithNote)) rows have a note but no category; they are not stored.")
                    .font(.caption).foregroundStyle(.orange)
            }
            Text(r.categories.sorted { ($0.value, $1.key) > ($1.value, $0.key) }
                .map { "\($0.key) \(SpotFormat.int($0.value))" }.joined(separator: " · "))
                .font(.caption).foregroundStyle(.secondary)
            if !r.stored {
                Button("Store as Reference Set") { Task { await service.storeImport() } }
                    .buttonStyle(.borderedProminent)
                    .disabled(service.busy)
            }
        }
    }

    // MARK: - Reference sets

    private var setsBox: some View {
        GroupBox("Reference sets") {
            VStack(alignment: .leading, spacing: 10) {
                if let sets = service.referenceSets?.sets, !sets.isEmpty {
                    ForEach(sets) { set in setRow(set) }
                } else if !service.trainingMessage.isEmpty {
                    Text(service.trainingMessage).foregroundStyle(.orange).textSelection(.enabled)
                } else {
                    Text(service.loadingReferences ? "Reading the reference sets…" : "No reference set yet.")
                        .foregroundStyle(.secondary)
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private func setRow(_ set: SpotReferenceSet) -> some View {
        HStack(alignment: .top) {
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 8) {
                    Text(set.name).font(.headline)
                    Text(set.isPeopleJudged ? "People-judged" : "Assistant-judged")
                        .font(.caption2).bold()
                        .padding(.horizontal, 7).padding(.vertical, 2)
                        .background((set.isPeopleJudged ? Color.green : Color.orange).opacity(0.16), in: Capsule())
                        .foregroundStyle(set.isPeopleJudged ? .green : .orange)
                }
                Text("\(set.language) · judged by \(set.judgedBy) · \(SpotFormat.date(set.at)) · \(SpotFormat.int(set.posts)) posts, "
                     + "practice \(SpotFormat.int(set.practice)), held out \(SpotFormat.int(set.heldOut))")
                    .font(.caption).foregroundStyle(.secondary)
                if set.heldOut == 0 {
                    Text("No held-out part").font(.caption).foregroundStyle(.secondary)
                } else if let seen = set.heldOutSeen {
                    Text("Held-out part looked at: \(seen.how). Practice only.").font(.caption).foregroundStyle(.secondary)
                } else {
                    Text("Held-out part not looked at: it can decide one candidate.").font(.caption).foregroundStyle(.green)
                }
            }
            Spacer()
            Button("Errors") {
                service.errorReference = set.name
                service.errorPart = "practice"
            }
        }
    }

    // MARK: - Errors

    private var errorsBox: some View {
        GroupBox("Errors") {
            VStack(alignment: .leading, spacing: 10) {
                Picker("Reference set", selection: $service.errorReference) {
                    ForEach(service.referenceSets?.sets ?? []) { set in Text(set.name).tag(set.name) }
                }
                Picker("Version", selection: $service.errorVersion) {
                    Text("Live (\(SpotFormat.shortVersion(service.referenceSets?.live[service.errorSet?.language ?? ""] ?? "")))")
                        .tag("live")
                    ForEach(service.errorVersions, id: \.self) { version in
                        Text(SpotFormat.shortVersion(version)).tag(version)
                    }
                }
                HStack {
                    Picker("Part", selection: $service.errorPart) {
                        Text("Practice").tag("practice")
                        Text("Held out").tag("held_out")
                        Text("All").tag("all")
                    }
                    .pickerStyle(.segmented)
                    Button(service.errorsWouldOpenHeldOut ? "Open Held-Out Part…" : "Show Errors") {
                        if service.errorsWouldOpenHeldOut { service.confirmHeldOut = true } else { Task { await service.loadErrors() } }
                    }
                    .disabled(service.errorReference.isEmpty || service.loadingErrors)
                }
                if service.errorsWouldOpenHeldOut {
                    Text("The held-out part is closed. Opening it makes it practice for good.")
                        .font(.caption).foregroundStyle(.orange)
                }
                errorsList
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    @ViewBuilder
    private var errorsList: some View {
        if let list = service.errorList, list.reference == service.errorReference {
            Text("\(SpotFormat.shortVersion(list.version)) against '\(list.reference)' (\(partName(list.part))): agrees on "
                 + "\(SpotFormat.int(list.count("agree"))) of \(SpotFormat.int(list.count("sure"))) sure posts (antisemitic or not)")
                .font(.headline)
            Text("False alarms \(list.count("false_alarm")) · missed \(list.count("miss")) · wrong category "
                 + "\(list.count("wrong_category")) of \(list.count("wrong_category") + list.count("same_category")) · "
                 + "they could not decide \(list.count("reference_unsure")) · no answer from this version \(list.count("not_answered"))")
                .font(.caption).foregroundStyle(.secondary)
            Picker("Show", selection: $service.errorKind) {
                Text("All \(list.errors.count)").tag("")
                Text("False alarms \(list.count("false_alarm"))").tag("false_alarm")
                Text("Missed \(list.count("miss"))").tag("miss")
                Text("Wrong category \(list.count("wrong_category"))").tag("wrong_category")
            }
            .pickerStyle(.segmented)
            LazyVStack(alignment: .leading, spacing: 4) {
                ForEach(service.shownErrors) { entry in
                    Button { service.selectedErrorID = entry.id } label: { errorRow(entry) }
                        .buttonStyle(.plain)
                }
            }
        } else if !service.errorsMessage.isEmpty {
            Text(service.errorsMessage).foregroundStyle(.orange).textSelection(.enabled)
        } else {
            Text(service.loadingErrors ? "Reading the errors…" : "Choose a reference set.").foregroundStyle(.secondary)
        }
    }

    private func errorRow(_ entry: SpotErrorEntry) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack {
                Text("ID \(entry.itemID)").bold()
                Text(entry.kindTitle).foregroundStyle(kindTint(entry.kind))
                Text(partName(entry.part)).foregroundStyle(.secondary)
                Spacer()
                Text("SPOT: \(entry.spot.category) · them: \(entry.reference.category)").foregroundStyle(.secondary)
            }
            .font(.callout)
            if let text = entry.text {
                Text(" ".join(text)).font(.caption).foregroundStyle(.secondary).lineLimit(1)
            }
        }
        .padding(8)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(service.selectedErrorID == entry.id ? Color.accentColor.opacity(0.18) : Color.clear,
                    in: RoundedRectangle(cornerRadius: 8))
        .contentShape(Rectangle())
    }

    // MARK: - One error, side by side

    @ViewBuilder
    private var detail: some View {
        if let entry = service.selectedError, let list = service.errorList {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Text("ID \(entry.itemID) · \(entry.kindTitle) · \(partName(entry.part))").font(.title3).bold()
                    GroupBox("Post") {
                        Text(entry.text ?? "").textSelection(.enabled)
                            .frame(maxWidth: .infinity, alignment: .leading).padding(6)
                    }
                    HStack(alignment: .top, spacing: 12) {
                        GroupBox("SPOT (\(SpotFormat.shortVersion(list.version)), round \(entry.spot.round))") {
                            VStack(alignment: .leading, spacing: 8) {
                                Text(entry.spot.category).font(.headline)
                                if entry.spot.unsure { Text("SPOT was not sure").font(.caption).foregroundStyle(.orange) }
                                if !entry.spot.reason.isEmpty { Text(entry.spot.reason).textSelection(.enabled) }
                                if !entry.spot.quote.isEmpty {
                                    Text("“\(entry.spot.quote)”").italic().foregroundStyle(.secondary).textSelection(.enabled)
                                }
                            }
                            .frame(maxWidth: .infinity, alignment: .leading).padding(6)
                        }
                        GroupBox("Them (\(list.judgedBy))") {
                            VStack(alignment: .leading, spacing: 8) {
                                Text(entry.reference.category).font(.headline)
                                if !entry.reference.also.isEmpty {
                                    Text("Also right: \(entry.reference.also.joined(separator: ", "))").font(.caption)
                                }
                                Text(entry.reference.note.isEmpty ? "No note" : entry.reference.note)
                                    .foregroundStyle(entry.reference.note.isEmpty ? .secondary : .primary)
                                    .textSelection(.enabled)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading).padding(6)
                        }
                    }
                }
                .padding(16)
            }
        } else {
            ContentUnavailableView("No error selected", systemImage: "text.magnifyingglass",
                                   description: Text("Choose an error to see the post, SPOT's answer and theirs side by side."))
        }
    }

    private func partName(_ part: String) -> String {
        switch part {
        case "held_out": "held out"
        case "all": "all parts"
        default: part
        }
    }

    private func kindTint(_ kind: String) -> Color {
        switch kind {
        case "false_alarm": .orange
        case "miss": .red
        default: .blue
        }
    }
}

private extension String {
    /// The words of a text on one line.
    func join(_ text: String) -> String { text.split(whereSeparator: \.isWhitespace).joined(separator: self) }
}
