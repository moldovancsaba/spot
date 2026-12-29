import AppKit
import SwiftUI

struct SpotWorkspaceView: View {
    @ObservedObject var service: SpotCoreService
    @AppStorage("spot.dashboard.topChromeCollapsed") private var topChromeCollapsed: Bool = true

    var body: some View {
        VStack(spacing: 0) {
            topChrome
                .padding(.horizontal, 24)
                .padding(.top, 20)
                .padding(.bottom, 12)

            Divider()

            currentPageContent
        }
        .frame(minWidth: 1180, minHeight: 760)
    }

    private var topChrome: some View {
        VStack(spacing: 12) {
            HStack(spacing: 10) {
                Button {
                    withAnimation(.easeInOut(duration: 0.2)) {
                        topChromeCollapsed.toggle()
                    }
                } label: {
                    Label(
                        topChromeCollapsed ? "Show Live Run" : "Hide Live Run",
                        systemImage: topChromeCollapsed ? "sidebar.right" : "sidebar.left"
                    )
                    .labelStyle(.iconOnly)
                }
                .buttonStyle(.bordered)
                .help(topChromeCollapsed ? "Expand the live run bar" : "Collapse the live run bar")

                ForEach(SpotAppPage.allCases) { page in
                    Button(page.title) {
                        service.navigate(to: page)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(service.currentPage == page ? .teal : .gray.opacity(0.35))
                }

                Spacer()

                if topChromeCollapsed {
                    compactRuntimeBadge
                }

                Button("Refresh Runtime") {
                    Task { await service.refreshRuntimeSnapshot() }
                }
            }

            if !service.loadError.isEmpty {
                banner(service.loadError, tint: .red)
            }
            if !service.actionMessage.isEmpty {
                HStack {
                    Text(service.actionMessage).textSelection(.enabled)
                    Button("Dismiss") { service.actionMessage = "" }.buttonStyle(.link)
                    Spacer()
                }
                .font(.callout)
            }

            if !topChromeCollapsed {
                SpotLiveProcessStripView(service: service)
                    .transition(.move(edge: .top).combined(with: .opacity))
            }
        }
    }

    private var compactRuntimeBadge: some View {
        HStack(spacing: 10) {
            Circle()
                .fill(SpotFormat.stateTint(service.stateLabel))
                .frame(width: 9, height: 9)

            VStack(alignment: .leading, spacing: 2) {
                Text(service.activeJob.map { "\(service.stateLabel) · \($0.name)" } ?? service.stateLabel)
                    .font(.subheadline)
                    .fontWeight(.semibold)
                    .lineLimit(1)
                Text(service.activeJob.map(badgeProgress) ?? "No job yet")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
        .background(Color(NSColor.controlBackgroundColor))
        .clipShape(Capsule())
    }

    private func badgeProgress(_ job: SpotJob) -> String {
        var text = "\(SpotFormat.percent(job.progressPercent)) · \(SpotFormat.int(job.displayProcessed)) of \(SpotFormat.int(job.totalRows)) rows"
        if let version = job.liveVersion {
            text += " · \(SpotFormat.shortVersion(version))"
            if let older = job.olderRows, older > 0 { text += " · \(SpotFormat.int(older)) on older versions" }
        }
        return text
    }

    @ViewBuilder
    private var currentPageContent: some View {
        switch service.currentPage {
        case .dashboard:
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    hero
                    SpotHomePanels(service: service)
                    missionRow
                    intakeAndQueueRow
                    runsAndDetailRow
                    validationAndLogs
                }
                .padding(24)
            }
        case .control:
            ScrollView {
                SpotControlCenterView(service: service)
                    .padding(24)
            }
        case .intake:
            ScrollView {
                SpotIntakeWorkspaceView(service: service)
                    .padding(24)
            }
        case .review:
            SpotReviewWorkspaceView(service: service)
                .padding(24)
        case .reports:
            SpotReportsWorkspaceView(service: service).padding(24)
        case .outputs:
            SpotOutputsWorkspaceView(service: service).padding(24)
        case .training:
            SpotTrainingWorkspaceView(service: service).padding(24)
        case .languages:
            SpotLanguagesWorkspaceView(service: service).padding(24)
        case .queue:
            ScrollView {
                SpotQueueWorkspaceView(service: service)
                    .padding(24)
            }
        case .operations:
            ScrollView {
                SpotArtifactWorkspaceView(service: service)
                    .padding(24)
            }
        }
    }

    private var hero: some View {
        HStack(alignment: .center, spacing: 18) {
            VStack(alignment: .leading, spacing: 6) {
                Text("{spot}")
                    .font(.system(size: 28, weight: .bold, design: .serif))
                Text("Operations Dashboard")
                    .font(.title2)
                    .fontWeight(.semibold)
                Text("Checks another system's antisemitism flags on this Mac: the whole job, every decision with its evidence, and operator controls.")
                    .foregroundStyle(.secondary)
                    .lineLimit(2)
            }

            Spacer()

            VStack(alignment: .trailing, spacing: 4) {
                Text("LOCAL OPERATOR SURFACE")
                    .font(.caption)
                    .fontWeight(.semibold)
                    .tracking(1.5)
                    .foregroundStyle(.teal)
                Text("24/7 service · model on this Mac only")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
        }
        .padding(.horizontal, 22)
        .padding(.vertical, 18)
        .background(Color(NSColor.windowBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 24))
    }

    private var missionMetricColumns: [GridItem] {
        Array(repeating: GridItem(.flexible(minimum: 160), spacing: 14), count: 6)
    }

    private var missionHeader: some View {
        HStack(alignment: .top, spacing: 14) {
            VStack(alignment: .leading, spacing: 16) {
                SpotSectionTitle(title: "MISSION CONTROL",
                                 detail: "Processing status, operator controls, throughput, and queue pressure for the whole job and the batch in work.")
                HStack(spacing: 14) {
                    Button("Pause Processing") { Task { await service.pauseProcessing() } }
                        .disabled(!service.canPause || service.busy)
                    Button("Resume Processing") { Task { await service.resumeProcessing() } }
                        .disabled(!service.canResume || service.busy)
                    Button("Restart Service") { Task { await service.restartService() } }
                        .tint(.orange)
                        .disabled(!service.serviceRunning || service.busy)
                    Button("Start Service") { Task { await service.startService() } }
                        .disabled(service.serviceRunning || service.busy)
                    Button("Add Sheet…") { Task { await service.pickAndSubmitWorkbook() } }
                        .disabled(service.busy)
                }
                Text(service.stateExplanation)
                    .foregroundStyle(.secondary)
                    .lineLimit(3)
                    .textSelection(.enabled)
            }
            .frame(maxWidth: .infinity, alignment: .leading)

            VStack(alignment: .leading, spacing: 16) {
                SpotSectionTitle(title: "OPERATIONAL SNAPSHOT",
                                 detail: "The job from its first row to its last. Closing this window does not stop the 24/7 check.")
                if service.pickerJobs.count > 1 {
                    jobPicker
                } else if let job {
                    Text(job.name).font(.title3).fontWeight(.semibold)
                }
            }
            .frame(width: 400, alignment: .leading)
        }
    }

    private var jobPicker: some View {
        Picker("Job", selection: Binding(get: { service.selectedJobID }, set: { service.selectJob($0) })) {
            ForEach(service.pickerJobs) { job in
                Text("\(job.name) · \(SpotFormat.int(job.displayProcessed)) of \(SpotFormat.int(job.totalRows))").tag(job.id)
            }
        }
    }

    private var missionRow: some View {
        VStack(alignment: .leading, spacing: 16) {
            missionHeader

            LazyVGrid(columns: missionMetricColumns, alignment: .leading, spacing: 14) {
                metricCard("RUN STATE", service.stateLabel, stateSubline, icon: "gauge.with.needle",
                           series: (job?.isRejudging == true) ? [] : (history?.progress ?? []),
                           tint: SpotFormat.stateTint(service.stateLabel))
                metricCard(job?.isRejudging == true ? "LIVE VERSION ROWS" : "PROCESSED ROWS",
                           SpotFormat.int(job?.displayProcessed), processedRowsSubline,
                           icon: "list.bullet.clipboard",
                           series: (job?.isRejudging == true) ? [] : (history?.processed ?? []))
                metricCard("TOTAL ROWS", SpotFormat.int(job?.totalRows), totalRowsSubline,
                           icon: "square.stack.3d.up", series: [])
                metricCard("ROW PROGRESS", SpotFormat.percent(job?.progressPercent), rowProgressSubline,
                           icon: "chart.line.uptrend.xyaxis",
                           series: (job?.isRejudging == true) ? [] : (history?.progress ?? []))
                metricCard("BATCH RECORDS", SpotFormat.int(job?.partsTotal), batchRecordsSubline,
                           icon: "tray.full", series: [])
                metricCard("DELIVERED BATCHES", SpotFormat.int(job?.displayDeliveredBatches), deliveredSubline,
                           icon: "checklist", series: [],
                           tint: (job?.partsProblem ?? 0) > 0 ? .orange : .primary)
                metricCard("ROWS TO JUDGE", SpotFormat.int(job?.workLeft ?? job?.remaining), rowsToJudgeSubline,
                           icon: "hourglass.bottomhalf.filled",
                           series: (job?.isRejudging == true) ? [] : (history?.remaining ?? []))
                metricCard("AVERAGE SECONDS PER ROW", SpotFormat.seconds(job?.secondsPerRow),
                           SpotFormat.delta(current: history?.secondsPerRow.last, baseline: job?.secondsPerRow,
                                            against: "latest 10 min vs job average"),
                           icon: "timer", series: history?.secondsPerRow ?? [],
                           tint: SpotFormat.deviationTint(current: history?.secondsPerRow.last, baseline: job?.secondsPerRow))
                metricCard("MODEL PROCESSING TIME", SpotFormat.duration(job?.modelSeconds),
                           "Started \(SpotFormat.date(job?.startedAt))", icon: "clock.arrow.circlepath",
                           series: history?.elapsed ?? [])
                if job?.hasTheirCategories ?? true {
                    metricCard("DISPUTED ROWS", SpotFormat.int(job?.counts.verdict("dispute")),
                               "\(shareOfJudged("dispute")) of rows with their category",
                               icon: "flag.badge.ellipsis", series: history?.disputeShare ?? [])
                } else {
                    metricCard("DISPUTED ROWS", "-", "The sheet has no categories from the sender: nothing to dispute",
                               icon: "flag.badge.ellipsis", series: [])
                }
                metricCard("NOT SURE", SpotFormat.int(job?.counts.unsure),
                           "\(SpotFormat.share(job?.counts.unsure ?? 0, of: job?.counts.judged ?? 0)) of checked rows: SPOT is not sure",
                           icon: "exclamationmark.bubble",
                           series: (job?.hasTheirCategories ?? true) ? (history?.unsureShare ?? []) : [])
                metricCard("SEGMENT QUEUE", SpotFormat.int(job?.partsQueued), segmentSubline,
                           icon: "square.3.layers.3d.down.right", series: [])
            }

            if let job {
                HStack(spacing: 12) {
                    SpotChip(text: "Agree: \(SpotFormat.int(job.counts.verdict("confirm")))")
                    SpotChip(text: "SPOT says antisemitic: \(SpotFormat.int(job.counts.antisemitic))")
                    SpotChip(text: "Antisemitic rate: \(SpotFormat.share(job.counts.antisemitic, of: job.counts.judged))")
                    SpotChip(text: "Quote not found: \(SpotFormat.int(job.counts.quoteNotFound))")
                    SpotChip(text: "Not assessed: \(SpotFormat.int(job.counts.verdict("not_assessed")))")
                    SpotChip(text: "Failed: \(SpotFormat.int(job.failed))")
                    if job.counts.noCategory > 0 {
                        SpotChip(text: "No category from them: \(SpotFormat.int(job.counts.noCategory)) · SPOT says antisemitic: \(SpotFormat.int(job.counts.noCategoryAntisemitic))")
                    }
                }
            }

            if let pause = service.snapshot?.pause, pause.by == "safeguard" {
                banner("{spot} paused itself: \(pause.reason). Find the cause before resuming.", tint: .orange)
            }
            ForEach(service.snapshot?.alerts.prefix(3).map { $0 } ?? []) { alert in
                banner("\(SpotFormat.date(alert.at)) · \(SpotFormat.outcome(alert.kind)): \(alert.detail)", tint: .orange)
                    .help(alert.ref)
            }
        }
        .padding(20)
        .background(Color(NSColor.windowBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 28))
    }

    private var intakeAndQueueRow: some View {
        HStack(alignment: .top, spacing: 20) {
            VStack(alignment: .leading, spacing: 16) {
                SpotSectionTitle(title: "UPLOAD INTAKE",
                                 detail: "The folders the 24/7 worker watches and writes to.")

                VStack(alignment: .leading, spacing: 12) {
                    Text("Folders")
                        .font(.title2)
                        .fontWeight(.semibold)
                    Text("A sheet in the inbox is checked ahead of the backlog. Results that pass every automatic check go to Results; the others are held.")
                        .foregroundStyle(.secondary)
                    VStack(alignment: .leading, spacing: 10) {
                        if let folders = service.snapshot?.folders {
                            folderRow("Open Inbox Folder", folders.inbox)
                            folderRow("Open Backlog Folder", folders.backlog)
                            folderRow("Open Results Folder", folders.out)
                            folderRow("Open Held Folder", folders.held)
                            folderRow("Open Failed Folder", folders.failed)
                        }
                        Text(queueSentence)
                            .foregroundStyle(.secondary)
                            .lineLimit(3)
                    }
                }
                .padding(18)
                .frame(maxWidth: .infinity, alignment: .leading)
                .overlay(
                    RoundedRectangle(cornerRadius: 22)
                        .stroke(style: StrokeStyle(lineWidth: 1.2, dash: [5, 5]))
                        .foregroundStyle(.teal.opacity(0.45))
                )
            }
            .padding(20)
            .background(Color(NSColor.windowBackgroundColor))
            .clipShape(RoundedRectangle(cornerRadius: 28))
            .frame(maxWidth: .infinity, alignment: .leading)

            VStack(alignment: .leading, spacing: 16) {
                SpotSectionTitle(title: "INBOX ACTIVITY")
                if recentBatches.isEmpty {
                    emptyCard("No sheets received yet.")
                } else {
                    ForEach(recentBatches) { batch in
                        batchCard(batch)
                    }
                }
            }
            .padding(20)
            .background(Color(NSColor.windowBackgroundColor))
            .clipShape(RoundedRectangle(cornerRadius: 28))
            .frame(maxWidth: 720, alignment: .leading)
        }
    }

    private func folderRow(_ title: String, _ path: String) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Button(title) { service.openFolder(path) }
            Text(path)
                .foregroundStyle(.secondary)
                .lineLimit(1)
                .truncationMode(.middle)
                .help(path)
                .textSelection(.enabled)
        }
    }

    private var runsAndDetailRow: some View {
        HStack(alignment: .top, spacing: 20) {
            VStack(alignment: .leading, spacing: 20) {
                VStack(alignment: .leading, spacing: 16) {
                    HStack {
                        SpotSectionTitle(title: "JOBS",
                                         detail: "Every sheet that was sent, shown whole, however many batches it is checked in.")
                        Spacer()
                        Button("Refresh Inventory") { Task { await service.refreshRuntimeSnapshot() } }
                    }
                    jobKindPicker
                    if service.visibleJobs.isEmpty {
                        emptyCard(service.jobKindFilter == "client" ? "No client jobs yet." : "No jobs here.")
                    } else {
                        ForEach(service.visibleJobs) { job in
                            jobCard(job)
                        }
                    }
                }
                .padding(20)
                .background(Color(NSColor.windowBackgroundColor))
                .clipShape(RoundedRectangle(cornerRadius: 28))

                VStack(alignment: .leading, spacing: 16) {
                    SpotSectionTitle(title: "JOB DETAIL",
                                     detail: "All batches of the selected job. Click a square to open that batch.")
                    if let job {
                        VStack(alignment: .leading, spacing: 12) {
                            summaryRow("Job", job.name)
                            summaryRow("State", SpotFormat.outcome(job.state).uppercased())
                            summaryRow("Sheet rows", SpotFormat.int(job.sheetRows))
                            summaryRow("With category", "\(SpotFormat.int(job.flaggedRows)) — SPOT agrees, disputes or is unsure")
                            if job.unflaggedRows > 0 {
                                summaryRow("No category", job.uncategorisedQueued > 0
                                    ? "\(SpotFormat.int(job.unflaggedRows)) — checked after the others; SPOT gives its own category"
                                    : "\(SpotFormat.int(job.unflaggedRows)) — not queued")
                            }
                            summaryRow("Checked", "\(SpotFormat.int(job.processed)) (\(SpotFormat.percent(job.progressPercent)))")
                            if let version = job.liveVersion {
                                summaryRow("Live version", "\(SpotFormat.shortVersion(version)) · \(SpotFormat.int(job.liveRows)) rows"
                                    + ((job.olderRows ?? 0) > 0 ? " · \(SpotFormat.int(job.olderRows)) still on an older version, judged again" : ""))
                                    .help(version)
                            }
                            if let reasons = job.heldReasons, !reasons.isEmpty {
                                summaryRow((job.partsProblem > 0) ? "Held (look at)" : "Held (expected)",
                                           reasons.map { "\($0.reason) — \($0.groups) group(s)" }.joined(separator: "\n"))
                            }
                            summaryRow("Last result", SpotFormat.date(job.lastResultAt))
                            summaryRow("Time left", job.etaSeconds == nil ? "-" : SpotFormat.duration(job.etaSeconds))
                            SpotSegmentMap(parts: job.parts) { service.openBatch($0) }
                            HStack(spacing: 12) {
                                Button("Open All Rows") { service.openRows(job: job.id) }
                                if job.hasTheirCategories {
                                    Button("Open Disputes") { service.openRows(job: job.id, view: "disputes") }
                                } else {
                                    Button("Open Not-Sure Rows") { service.openRows(job: job.id, view: "spot_unsure") }
                                }
                                Button("Open Reports") { service.openReport(job: job.id) }
                                Button("Open Operations") { service.navigate(to: .operations) }
                            }
                        }
                    } else {
                        emptyCard("No job to show yet.")
                    }
                }
                .padding(20)
                .background(Color(NSColor.windowBackgroundColor))
                .clipShape(RoundedRectangle(cornerRadius: 28))
            }
            .frame(maxWidth: .infinity)

            VStack(alignment: .leading, spacing: 20) {
                VStack(alignment: .leading, spacing: 16) {
                    SpotSectionTitle(title: "QUEUE OVERVIEW",
                                     detail: "High-level queue visibility stays in view; raw diagnostics are available only when needed.")

                    LazyVGrid(columns: twoColumns, spacing: 14) {
                        metricCard("NEW SHEETS WAITING", SpotFormat.int(service.snapshot?.queue.inboxFiles),
                                   "In the inbox, taken first", icon: "tray.2", series: [], tint: .teal)
                        metricCard("BACKLOG BATCHES", SpotFormat.int(service.snapshot?.queue.backlogFiles),
                                   "Taken one at a time", icon: "square.grid.3x3.square", series: [], tint: .purple)
                        metricCard("BACKLOG ROWS", SpotFormat.int(service.snapshot?.queue.backlogRows),
                                   "Rows still queued", icon: "square.stack.3d.up", series: [], tint: .orange)
                        metricCard("ROWS LEFT IN THIS GROUP", SpotFormat.int(service.snapshot?.queue.currentRowsLeft),
                                   "\(SpotFormat.int(service.snapshot?.queue.openRows)) in all planned rounds",
                                   icon: "bolt.horizontal.circle", series: [], tint: .green)
                    }

                    thisMac

                    DisclosureGroup("Raw Queue Diagnostics") {
                        Text(rawQueueDiagnostics)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .textSelection(.enabled)
                            .font(.system(.body, design: .monospaced))
                            .padding(.top, 8)
                    }
                }
                .padding(20)
                .background(Color(NSColor.windowBackgroundColor))
                .clipShape(RoundedRectangle(cornerRadius: 28))

                actionDock
            }
            .frame(maxWidth: 720)
        }
    }

    private var thisMac: some View {
        HStack(spacing: 10) {
            if let snapshot = service.snapshot {
                SpotChip(text: snapshot.model.up ? (snapshot.model.loaded ? "Model loaded" : "Model server ready")
                                                 : "Model server not answering",
                         tint: snapshot.model.up ? .primary : .red)
                SpotChip(text: "Free memory \(snapshot.memory.freePct)%")
                SpotChip(text: String(format: "Swap in use %.2f GB", snapshot.memory.swapUsedGB))
            }
        }
    }

    private var actionDock: some View {
        VStack(alignment: .leading, spacing: 16) {
            SpotSectionTitle(title: "ACTIONS")
            HStack {
                Button("Refresh Runtime") { Task { await service.refreshRuntimeSnapshot() } }
                Button("Open Intake") { service.navigate(to: .intake) }
                Button("Open Review") { service.navigate(to: .review) }
                    .disabled(job == nil)
                Button("Open Operations") { service.navigate(to: .operations) }
            }
            HStack {
                Button("Open Results Folder") { service.openResultsFolder() }
                Button("Open Logs") { service.openLogs() }
                Button("Open Memory Log") { service.openMemoryLog() }
            }
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(NSColor.windowBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 28))
    }

    private var validationAndLogs: some View {
        VStack(alignment: .leading, spacing: 20) {
            GroupBox("Validation") {
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Button(service.checkingHealth ? "Checking…" : "Run Health Check") {
                            Task { await service.runHealthCheck() }
                        }
                        .disabled(service.checkingHealth)
                        if let report = service.healthReport {
                            Text(report.ok ? "All checks passed" : "A check failed")
                                .foregroundStyle(report.ok ? .green : .orange)
                        }
                    }
                    ForEach(service.healthReport?.checks ?? []) { check in
                        HStack(alignment: .firstTextBaseline) {
                            Image(systemName: check.ok ? "checkmark.circle.fill" : "exclamationmark.triangle.fill")
                                .foregroundStyle(check.ok ? .green : .orange)
                            Text(check.name)
                            Text(check.detail).foregroundStyle(.secondary).lineLimit(2)
                        }
                    }
                }
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
            }

            GroupBox("Training log") {
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 8) {
                        if (service.snapshot?.journal ?? []).isEmpty {
                            Text("Nothing logged yet").foregroundStyle(.secondary)
                        }
                        ForEach(service.snapshot?.journal ?? []) { entry in
                            VStack(alignment: .leading, spacing: 2) {
                                HStack(spacing: 8) {
                                    Text(SpotFormat.date(entry.at)).foregroundStyle(.secondary)
                                    Text(entry.kind.replacingOccurrences(of: "_", with: " ")).fontWeight(.semibold)
                                    if let language = entry.language { Text(language.uppercased()) }
                                    Text("by \(entry.by)").foregroundStyle(.secondary)
                                }
                                .font(.caption)
                                Text(entry.summary)
                                    .frame(maxWidth: .infinity, alignment: .leading)
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                        }
                    }
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .frame(minHeight: 220, maxHeight: 320)
            }

            GroupBox("Logs") {
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 6) {
                        ForEach(Array((service.snapshot?.log ?? []).reversed().enumerated()), id: \.offset) { _, line in
                            Text(line)
                                .font(.system(.caption, design: .monospaced))
                                .frame(maxWidth: .infinity, alignment: .leading)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .frame(minHeight: 220, maxHeight: 280)
            }
        }
    }

    // MARK: - Values

    private var job: SpotJob? { service.activeJob }
    private var history: SpotHistory? { service.activeJob?.history }

    private var stateSubline: String {
        guard let batch = service.currentBatch else { return "No batch in work" }
        let version = batch.version.map { " · \(SpotFormat.shortVersion($0))" } ?? ""
        return "\(batch.name) · round \(batch.round)\(version)" + ((batch.test ?? false) ? " · training test" : "")
    }

    private var processedRowsSubline: String {
        if let job, job.isRejudging {
            let ver = job.liveVersion.map(SpotFormat.shortVersion) ?? "live version"
            var parts = ["On \(ver)"]
            if let batch = service.currentBatch, job.parts.contains(where: { $0.batchID == batch.batchID }) {
                parts.append("batch in work: \(batch.done)/\(batch.total)")
            }
            if let older = job.olderRows, older > 0 {
                parts.append("\(SpotFormat.int(older)) on older version")
            }
            return parts.joined(separator: " · ")
        }
        if let batch = service.currentBatch, job?.parts.contains(where: { $0.batchID == batch.batchID }) == true {
            return "Batch in work: \(batch.done)/\(batch.total) rows"
        }
        return "Rows with a saved decision"
    }

    private var rowProgressSubline: String {
        let eta = SpotFormat.eta(job?.etaSeconds)
        if let job, job.isRejudging, let ver = job.liveVersion {
            return "On \(SpotFormat.shortVersion(ver)) · \(eta)"
        }
        return eta
    }

    private var totalRowsSubline: String {
        guard let job else { return "" }
        if job.flaggedRows == 0 {
            return "No categories from the sender: SPOT gives its own"
        }
        if job.uncategorisedQueued > 0 {
            return "\(SpotFormat.int(job.flaggedRows)) with their category, \(SpotFormat.int(job.uncategorisedQueued)) without"
        }
        return job.unflaggedRows > 0
            ? "Rows with a category, of \(SpotFormat.int(job.sheetRows)) in the sheet"
            : "Rows in this job"
    }

    private var batchRecordsSubline: String {
        guard let job else { return "" }
        return job.split ? "Batches this job is checked in" : "One sheet, one batch"
    }

    private var deliveredSubline: String {
        guard let job else { return "" }
        if job.partsProblem > 0 { return "\(job.partsProblem) held for a fault or stopped: look at them" }
        if let waiting = job.partsHeldForRelease, waiting > 0 {
            return "\(waiting) held until \(languageName(job.language)) is released (expected)"
        }
        if job.isRejudging {
            let ver = job.liveVersion.map(SpotFormat.shortVersion) ?? "live"
            return "Done on \(ver) · \(job.partsDelivered) ever delivered"
        }
        return "None held or stopped"
    }

    private var rowsToJudgeSubline: String {
        guard let job else { return "" }
        if job.isRejudging, let ver = job.liveVersion {
            return "Remaining to finish on \(SpotFormat.shortVersion(ver))"
        }
        return (job.olderRows ?? 0) > 0 ? "Not yet checked, or judged again with the live version" : "Rows not yet checked"
    }

    private func languageName(_ code: String) -> String {
        service.snapshot?.languages.first { $0.code == code }?.name ?? code
    }

    private var jobKindPicker: some View {
        Picker("Show", selection: $service.jobKindFilter) {
            Text("Client work").tag("client")
            Text("Training and samples").tag("other")
            Text("All").tag("all")
        }
        .pickerStyle(.segmented)
        .frame(maxWidth: 420)
    }

    private var segmentSubline: String {
        guard let job else { return "No queued batches" }
        return "\(job.displayDeliveredBatches) delivered · \(job.partsRunning) in work · \(job.partsQueued) queued"
            + ((job.partsHeldForRelease ?? 0) > 0 ? " · \(job.partsHeldForRelease ?? 0) held until released" : "")
    }

    private func shareOfJudged(_ verdict: String) -> String {
        guard let counts = job?.counts else { return "-" }
        return SpotFormat.share(counts.verdict(verdict), of: counts.compared)
    }

    private var queueSentence: String {
        guard let queue = service.snapshot?.queue else { return "" }
        return "\(queue.inboxFiles) new sheet(s) waiting · \(queue.backlogFiles) backlog batch(es)"
    }

    private var recentBatches: [SpotBatch] {
        Array((service.snapshot?.batches ?? []).prefix(4))
    }

    private var rawQueueDiagnostics: String {
        guard let snapshot = service.snapshot else { return "No queue data loaded yet." }
        let jobs = snapshot.jobs.map { job in
            "\(job.name) · \(job.state) · rows \(job.processed)/\(job.totalRows) · batches \(job.partsDelivered)/\(job.partsTotal)"
        }.joined(separator: "\n")
        return """
        state=\(snapshot.state)
        worker_running=\(snapshot.workerRunning)
        inbox_files=\(snapshot.queue.inboxFiles)
        backlog_files=\(snapshot.queue.backlogFiles)
        open_rows=\(snapshot.queue.openRows)

        \(jobs)
        """
    }

    private var twoColumns: [GridItem] {
        Array(repeating: GridItem(.flexible(minimum: 160), spacing: 14), count: 2)
    }

    // MARK: - Pieces

    private func banner(_ text: String, tint: Color) -> some View {
        Text(text)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(14)
            .background(tint.opacity(0.12))
            .clipShape(RoundedRectangle(cornerRadius: 18))
            .textSelection(.enabled)
    }

    @ViewBuilder
    private func metricCard(_ label: String, _ value: String, _ sub: String, icon: String, series: [Double], tint: Color = .primary) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .top) {
                Image(systemName: icon)
                    .font(.headline)
                    .foregroundStyle(tint)
                    .frame(width: 34, height: 34)
                    .background(tint.opacity(0.12))
                    .clipShape(RoundedRectangle(cornerRadius: 10))
                Spacer()
                Text(label)
                    .font(.headline)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.trailing)
            }

            Spacer(minLength: 2)

            Text(value)
                .font(.system(size: 30, weight: .bold, design: .default))
                .foregroundStyle(tint)
                .lineLimit(1)
                .minimumScaleFactor(0.7)

            if !sub.isEmpty {
                Text(sub)
                    .foregroundStyle(.secondary)
                    .lineLimit(2)
                    .minimumScaleFactor(0.8)
            }

            Spacer(minLength: 4)

            SpotMetricSparklineView(values: series, color: tint)
                .frame(height: 56)
                .padding(.top, 6)
                .opacity(series.isEmpty ? 0 : 1)
            if let last = series.last, let first = series.dropLast().last {
                Text(trendText(last: last, previous: first))
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            } else {
                Text(series.isEmpty ? " " : "History building")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
        }
        .frame(maxWidth: .infinity, minHeight: 210, alignment: .leading)
        .padding(18)
        .background(
            LinearGradient(
                colors: [
                    Color(NSColor.controlBackgroundColor),
                    Color(NSColor.controlBackgroundColor).opacity(0.92)
                ],
                startPoint: .topLeading,
                endPoint: .bottomTrailing
            )
        )
        .overlay(
            RoundedRectangle(cornerRadius: 24)
                .stroke(Color.white.opacity(0.08), lineWidth: 1)
        )
        .clipShape(RoundedRectangle(cornerRadius: 24))
    }

    private func trendText(last: Double, previous: Double) -> String {
        guard previous != 0 else { return "Trend stabilizing" }
        let delta = ((last - previous) / abs(previous)) * 100
        let sign = delta > 0 ? "+" : ""
        return "\(sign)\(String(format: "%.1f", delta))% vs previous 10 minutes"
    }

    private func emptyCard(_ message: String) -> some View {
        Text(message)
            .frame(maxWidth: .infinity, minHeight: 120, alignment: .leading)
            .padding(18)
            .background(Color(NSColor.controlBackgroundColor))
            .clipShape(RoundedRectangle(cornerRadius: 22))
            .foregroundStyle(.secondary)
    }

    private func summaryRow(_ label: String, _ value: String) -> some View {
        HStack(alignment: .top) {
            Text(label)
                .foregroundStyle(.secondary)
                .frame(width: 120, alignment: .leading)
            Text(value)
                .textSelection(.enabled)
        }
    }

    private func jobCard(_ job: SpotJob) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text(job.name)
                        .font(.title3)
                        .fontWeight(.semibold)
                    Text("Language: \(job.language) · \(job.partsTotal) batch(es)" + (job.isClientWork ? "" : " · \(job.kind ?? "")"))
                        .foregroundStyle(.secondary)
                }
                Spacer()
                SpotChip(text: SpotFormat.outcome(job.state).uppercased(), tint: SpotFormat.stateTint(job.state))
            }
            ProgressView(value: Double(job.processed), total: Double(max(job.totalRows, 1)))
                .tint(.teal)
            Text("\(SpotFormat.int(job.processed)) of \(SpotFormat.int(job.totalRows)) rows · \(SpotFormat.percent(job.progressPercent)) · \(job.partsDelivered) delivered · \(job.partsQueued) queued"
                 + ((job.partsHeldForRelease ?? 0) > 0 ? " · \(job.partsHeldForRelease ?? 0) held until released" : "")
                 + (job.partsProblem > 0 ? " · \(job.partsProblem) held for a fault or stopped" : ""))
                .foregroundStyle(.secondary)
            HStack(spacing: 12) {
                Button(job.id == service.selectedJobID ? "Selected" : "Open Job Detail") { service.selectJob(job.id) }
                    .disabled(job.id == service.selectedJobID)
                Button("Rows") { service.openRows(job: job.id) }
                Button("Reports") { service.openReport(job: job.id) }
            }
        }
        .padding(18)
        .background(Color(NSColor.controlBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 24))
    }

    private func batchCard(_ batch: SpotBatch) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 4) {
                    Text(batch.name)
                        .font(.title3)
                        .fontWeight(.semibold)
                        .lineLimit(1)
                        .truncationMode(.middle)
                    Text("\(batch.hold == "release" ? "held until released" : SpotFormat.outcome(batch.outcome)) · round \(batch.round) · \(batch.done)/\(batch.total) rows"
                         + (batch.deliveredRound.map { batch.outcome == "delivered" ? "" : " · delivered in round \($0)" } ?? ""))
                        .foregroundStyle(batch.hold == "release" ? .blue : SpotFormat.stateTint(batch.outcome))
                }
                Spacer()
                SpotChip(text: SpotFormat.ago(batch.at))
            }
            if batch.verdicts.keys.contains(where: { ["confirm", "dispute", "unsure"].contains($0) }) {
                Text("Agree \(batch.verdicts["confirm"] ?? 0) · Dispute \(batch.verdicts["dispute"] ?? 0) · Unsure \(batch.verdicts["unsure"] ?? 0) · Not assessed \(batch.verdicts["not_assessed"] ?? 0)")
                    .foregroundStyle(.secondary)
            }
            if !batch.problems.isEmpty {
                Text(batch.problems.joined(separator: " • "))
                    .foregroundStyle(batch.hold == "release" ? Color.secondary : Color.orange)
                    .lineLimit(3)
            }
            HStack(spacing: 12) {
                Button("Batch Detail") { service.openBatch(batch.batchID) }
                if let path = batch.path {
                    Button("Show Result File") { service.reveal(path) }
                }
            }
        }
        .padding(18)
        .background(Color(NSColor.controlBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 24))
    }
}
