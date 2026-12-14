import SwiftUI

/// Outputs and deliveries (Phase 4): per-job delivery status, one-click package builder
/// (delivery or experts-check), and the deliveries register with SHA-256 fingerprints and "Mark as sent".
struct SpotOutputsWorkspaceView: View {
    @ObservedObject var service: SpotCoreService

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                header
                if !service.outputsMessage.isEmpty {
                    Text(service.outputsMessage)
                        .font(.callout)
                        .foregroundStyle(service.outputsIsError ? Color.orange : Color.green)
                        .textSelection(.enabled)
                }
                jobStatusBox
                buildBox
                registerBox
            }
            .padding(16)
        }
        .task { if service.deliveries == nil { await service.loadDeliveries() } }
        .confirmationDialog("Mark package as sent?",
                            isPresented: Binding(get: { service.pendingSendPackage != nil },
                                                 set: { if !$0 { service.pendingSendPackage = nil } }),
                            titleVisibility: .visible) {
            if let pkg = service.pendingSendPackage {
                Button("Mark '\(pkg.packageID)' as Sent") {
                    Task { await service.markPackageSent(pkg) }
                }
            }
            Button("Cancel", role: .cancel) { service.pendingSendPackage = nil }
        } message: {
            if let pkg = service.pendingSendPackage {
                Text("Records in the deliveries register and training log that \(pkg.packageID) "
                     + "(\(SpotFormat.int(pkg.rowCount)) rows, SHA-256 \(pkg.dataSHA256.prefix(12))…) was sent.")
            }
        }
    }

    private var header: some View {
        HStack {
            VStack(alignment: .leading, spacing: 2) {
                Text("Outputs & Deliveries").font(.largeTitle).bold()
                Text("Build verified client packages, inspect fingerprints, and record what was sent.")
                    .foregroundStyle(.secondary)
            }
            Spacer()
            Button("Scan Client Folder") { Task { await service.loadDeliveries(backfill: true) } }
                .disabled(service.busy)
            Button("Open Results Folder") { service.openResultsFolder() }
            Button("Refresh") { Task { await service.loadDeliveries() } }
                .disabled(service.busy)
        }
    }

    // MARK: - Per-job overview

    private var jobStatusBox: some View {
        GroupBox("Client jobs: delivered, held & packaged") {
            VStack(alignment: .leading, spacing: 10) {
                let jobs = (service.snapshot?.jobs ?? []).filter(\.isClientWork)
                if jobs.isEmpty {
                    Text("No client jobs yet.").foregroundStyle(.secondary)
                } else {
                    ForEach(jobs) { job in
                        let pkgs = (service.deliveries ?? []).filter { $0.jobID == job.id || $0.language == job.language }
                        let sentCount = pkgs.filter { $0.sentAt != nil }.count
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                Text("\(job.name) (\(job.language))").font(.headline)
                                Text("Groups: \(job.partsDelivered) delivered · \(job.partsHeldForRelease ?? 0) held for release · "
                                     + "\(job.partsProblem) held for fault · \(job.partsTotal) total")
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                            Spacer()
                            Text("\(pkgs.count) package\(pkgs.count == 1 ? "" : "s") (\(sentCount) sent)")
                                .font(.callout).foregroundStyle(.secondary)
                            Button("Select for Package") { service.selectPackageJob(job.id) }
                        }
                    }
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    // MARK: - Build package

    private var buildBox: some View {
        GroupBox("Build client package") {
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 12) {
                    Picker("Job", selection: Binding(
                        get: { service.packageJobID.isEmpty ? (service.activeJob?.id ?? "") : service.packageJobID },
                        set: { service.selectPackageJob($0) }
                    )) {
                        ForEach(service.snapshot?.jobs ?? []) { job in
                            Text("\(job.name) (\(job.language), \(SpotFormat.int(job.processed)) checked)").tag(job.id)
                        }
                    }
                    Picker("Kind", selection: $service.packageKind) {
                        Text("Delivery").tag("delivery")
                        Text("Experts' check").tag("experts-check")
                    }
                    .pickerStyle(.segmented)
                    .frame(width: 240)
                }
                HStack(spacing: 12) {
                    TextField("Rows (e.g. 1-500 or all)", text: $service.packageRows)
                        .frame(width: 190)
                    TextField("Short label (optional, e.g. first-500)", text: $service.packageName)
                    TextField("Recipient (optional)", text: $service.packageRecipient)
                }
                HStack(spacing: 12) {
                    TextField("Note for the covering letter (optional)", text: $service.packageNote)
                    Button("Build Package") { Task { await service.buildPackage() } }
                        .buttonStyle(.borderedProminent)
                        .disabled(service.busy)
                }
                Text("Writes the verified client .xlsx (role names only, no empty added cells), delivery evidence PDF "
                     + "with SHA-256 fingerprint, covering letter (.docx), and (for experts' check) the blind 3-tab "
                     + "experts' review sheet. Unreleased languages are allowed for experts' check and marked 'held, not released'.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    // MARK: - Deliveries register

    private var registerBox: some View {
        GroupBox("Deliveries register") {
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    TextField("Recipient when marking sent (optional)", text: $service.sendRecipient)
                    TextField("Note when marking sent (optional)", text: $service.sendNote)
                }
                if let list = service.deliveries, !list.isEmpty {
                    ForEach(list) { pkg in
                        deliveryRow(pkg)
                        Divider()
                    }
                } else {
                    Text(service.loadingDeliveries ? "Reading deliveries register…" : "No client packages registered yet.")
                        .foregroundStyle(.secondary)
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private func deliveryRow(_ pkg: SpotDelivery) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(pkg.packageID).font(.headline).textSelection(.enabled)
                pill(pkg.sentAt != nil ? "Sent \(SpotFormat.date(pkg.sentAt))" : "Not sent",
                     tint: pkg.sentAt != nil ? .green : .orange)
                pill(pkg.kind, tint: .teal)
                if pkg.heldUnreleased { pill("Held · not released", tint: .blue) }
                if pkg.backfilled { pill("Backfilled", tint: .gray) }
                Spacer()
                if pkg.folderExists {
                    Button("Open Folder") { service.openFolder(pkg.folder) }
                }
                if pkg.sentAt == nil {
                    Button("Mark as Sent…") {
                        service.sendRecipient = pkg.recipient
                        service.pendingSendPackage = pkg
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(service.busy)
                }
            }
            Text("\(pkg.jobName) · \(pkg.language) · \(SpotFormat.shortVersion(pkg.version)) · "
                 + "\(SpotFormat.int(pkg.rowCount)) rows (\(pkg.rowsSpec)) · built \(SpotFormat.date(pkg.builtAt)) by \(pkg.builtBy)"
                 + (pkg.recipient.isEmpty ? "" : " · to \(pkg.recipient)"))
                .font(.caption).foregroundStyle(.secondary)
            if !pkg.note.isEmpty {
                Text(pkg.note).font(.caption).foregroundStyle(.secondary)
            }
            ForEach(pkg.files) { file in
                HStack(spacing: 8) {
                    Text(file.role).font(.caption2).foregroundStyle(.secondary).frame(width: 92, alignment: .leading)
                    Text(file.name).font(.system(.caption, design: .monospaced)).lineLimit(1)
                    Spacer()
                    Text("sha256:\(file.sha256.prefix(12))").font(.system(.caption2, design: .monospaced))
                        .foregroundStyle(.secondary)
                }
            }
        }
        .padding(.vertical, 4)
    }

    private func pill(_ text: String, tint: Color) -> some View {
        Text(text)
            .font(.caption2).bold()
            .padding(.horizontal, 7).padding(.vertical, 2)
            .background(tint.opacity(0.16), in: Capsule())
            .foregroundStyle(tint)
    }
}
