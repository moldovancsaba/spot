import SwiftUI

struct SpotIntakeWorkspaceView: View {
    @ObservedObject var service: SpotCoreService

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Intake & Sources")
                        .font(.title2)
                        .fontWeight(.semibold)
                    Text("Inspect sheets before intake, record provenance, and auto-split large sheets into 500-row groups.")
                        .foregroundStyle(.secondary)
                }
                Spacer()
                Button("Choose Sheet to Preview…") { Task { await service.chooseSourceFile() } }
                    .buttonStyle(.borderedProminent)
                    .disabled(service.busy || service.inspectingSource)
                Button("Refresh Intake") {
                    Task {
                        await service.refreshRuntimeSnapshot()
                        await service.loadSources()
                    }
                }
            }

            if !service.sourceMessage.isEmpty {
                Text(service.sourceMessage)
                    .font(.callout)
                    .foregroundStyle(service.sourceIsError ? Color.orange : Color.green)
                    .textSelection(.enabled)
            }

            addSourceBox
            sourcesHistoryBox

            GroupBox("Watch Folder Automation") {
                VStack(alignment: .leading, spacing: 12) {
                    Text("Drop `.xlsx` files into a language folder inside the inbox. Accepted files move to done; files that cannot be read move to failed with the reason.")
                        .foregroundStyle(.secondary)
                    if let folders = service.snapshot?.folders {
                        Grid(alignment: .leading, horizontalSpacing: 16, verticalSpacing: 12) {
                            folderRow("Inbox Folder", folders.inbox)
                            folderRow("Backlog Folder", folders.backlog)
                            folderRow("Done Folder", folders.done)
                            folderRow("Failed Folder", folders.failed)
                            folderRow("Results Folder", folders.out)
                            folderRow("Held Folder", folders.held)
                        }
                    }
                    if let queue = service.snapshot?.queue {
                        Text("\(queue.inboxFiles) new sheet(s) waiting · \(queue.backlogFiles) backlog batch(es) · \(SpotFormat.int(queue.backlogRows)) backlog rows")
                            .foregroundStyle(.secondary)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }

            GroupBox("Intake Queue") {
                Picker("Show", selection: $service.jobKindFilter) {
                    Text("Client work").tag("client")
                    Text("Training and samples").tag("other")
                    Text("All").tag("all")
                }
                .pickerStyle(.segmented)
                .frame(maxWidth: 420)
                if service.visibleJobs.isEmpty {
                    ContentUnavailableView(
                        "No sheets yet",
                        systemImage: "tray",
                        description: Text("Add a sheet to start checking its flags.")
                    )
                } else {
                    List {
                        ForEach(service.visibleJobs) { job in
                            Section("\(job.name) — \(job.partsTotal) batch(es), \(SpotFormat.int(job.totalRows)) rows") {
                                ForEach(job.parts) { part in
                                    HStack {
                                        VStack(alignment: .leading, spacing: 3) {
                                            Text(part.file).lineLimit(1).truncationMode(.middle)
                                            Text(part.label)
                                                .font(.caption)
                                                .foregroundStyle(.secondary)
                                        }
                                        Spacer()
                                        if part.batchID != nil {
                                            Text("\(part.done)/\(part.rows)").foregroundStyle(.secondary)
                                        }
                                        Text(part.outcome == "held_for_release" ? "held until released" : SpotFormat.outcome(part.outcome))
                                            .foregroundStyle(part.outcome == "queued" ? .secondary : SpotFormat.stateTint(part.outcome))
                                            .frame(width: 150, alignment: .trailing)
                                        Button("Open") { if let id = part.batchID { service.openBatch(id) } }
                                            .disabled(part.batchID == nil)
                                    }
                                    .padding(.vertical, 2)
                                }
                            }
                        }
                    }
                    .listStyle(.inset)
                    .frame(minHeight: 320)
                }
            }
        }
        .padding(24)
        .frame(minWidth: 980, minHeight: 720)
        .task { if service.sourcesList == nil { await service.loadSources() } }
    }

    // MARK: - Add Source (Steps 3.1-3.3)

    private var addSourceBox: some View {
        GroupBox("Add Source (preview before intake)") {
            VStack(alignment: .leading, spacing: 12) {
                if service.inspectingSource {
                    HStack(spacing: 8) {
                        ProgressView().controlSize(.small)
                        Text("Inspecting \(service.sourceFile?.lastPathComponent ?? "sheet")… (no post text is logged)")
                            .foregroundStyle(.secondary)
                    }
                } else if let preview = service.sourceInspect {
                    VStack(alignment: .leading, spacing: 8) {
                        HStack {
                            Text(preview.fileName).font(.headline)
                            Spacer()
                            Text("SHA-256: \(preview.fileSHA256.prefix(12))…")
                                .font(.system(.caption, design: .monospaced)).foregroundStyle(.secondary)
                            Button("Clear") {
                                service.sourceFile = nil
                                service.sourceInspect = nil
                            }
                        }
                        Text("\(SpotFormat.int(preview.rows)) rows · \(SpotFormat.int(preview.uniqueTexts)) unique · "
                             + "\(SpotFormat.int(preview.duplicates)) duplicates · "
                             + (preview.willSplit
                                ? "auto-splits into \(preview.groups) groups of \(preview.splitSize)"
                                : "1 batch (inbox, ahead of backlog)")
                             + " · est. ~\(SpotFormat.duration(preview.estimatedSeconds)) at \(String(format: "%.1f", preview.secondsPerRow)) s/row")
                            .font(.callout)
                        Text(preview.flagSummary)
                            .font(.callout)
                            .foregroundStyle(preview.hasFlagColumn && preview.withCategory > 0 ? Color.primary : Color.orange)
                        Text("Columns found: " + preview.columns.sorted { $0.key < $1.key }
                            .map { "\($0.key)='\($0.value)'" }.joined(separator: ", "))
                            .font(.caption).foregroundStyle(.secondary)
                        Text("Language guess: \(preview.languageGuess.name) (\(preview.languageGuess.code ?? "?") · \(preview.languageGuess.confidence) confidence)")
                            .font(.caption).foregroundStyle(.teal)
                    }
                    Divider()
                    HStack(spacing: 12) {
                        Picker("Language", selection: $service.uploadLanguage) {
                            ForEach(service.snapshot?.languages ?? []) { language in
                                Text(language.name
                                     + ((language.paused ?? false) ? " (paused)" : "")
                                     + (language.tested ? "" : " (not released)")).tag(language.code)
                            }
                        }
                        .frame(width: 240)
                        Picker("Kind", selection: $service.sourceKind) {
                            Text("Client job").tag("client")
                            Text("Training test").tag("training")
                            Text("Sample").tag("sample")
                        }
                        .pickerStyle(.segmented)
                        .frame(width: 280)
                    }
                    HStack(spacing: 12) {
                        TextField("Country (e.g. HU, DE)", text: $service.sourceCountry).frame(width: 170)
                        TextField("Sender (e.g. TEV)", text: $service.sourceSender).frame(width: 180)
                        TextField("Purpose note (optional)", text: $service.sourcePurpose)
                    }
                    HStack {
                        Button(preview.willSplit ? "Confirm & Split into \(preview.groups) Groups" : "Confirm & Queue in Inbox") {
                            Task { await service.confirmIngestSource() }
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(service.busy || service.uploadLanguage.isEmpty)
                        Text("Records the source fingerprint and metadata in the sources register and training log.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                } else {
                    Text("Click 'Choose Sheet to Preview…' to inspect any .xlsx workbook before queuing: detected columns, "
                         + "with/without category counts, duplicates, language guess, and time estimate. Large sheets over "
                         + "500 rows are split automatically into 500-row groups as one job.")
                        .foregroundStyle(.secondary)
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private var sourcesHistoryBox: some View {
        GroupBox("Recorded sources") {
            VStack(alignment: .leading, spacing: 8) {
                if let list = service.sourcesList, !list.isEmpty {
                    ForEach(list.prefix(12)) { src in
                        HStack(alignment: .top) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text("\(src.fileName) (\(src.language)\(src.country.isEmpty ? "" : "/\(src.country)")) · \(src.kind)")
                                    .font(.callout).bold()
                                Text("\(SpotFormat.int(src.rowCount)) rows (\(SpotFormat.int(src.withCategory)) with category, "
                                     + "\(SpotFormat.int(src.withoutCategory)) without) · \(src.batchesCreated) group(s) · "
                                     + "\(SpotFormat.date(src.receivedAt))"
                                     + (src.sender.isEmpty ? "" : " · sender: \(src.sender)")
                                     + (src.purpose.isEmpty ? "" : " · \(src.purpose)"))
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                            Spacer()
                            if let jid = src.jobID {
                                Text(jid).font(.system(.caption2, design: .monospaced)).foregroundStyle(.secondary)
                            }
                        }
                    }
                } else {
                    Text(service.loadingSources ? "Loading sources…" : "No sources recorded via Add Source yet.")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private func folderRow(_ title: String, _ path: String) -> some View {
        GridRow {
            Text(title).foregroundStyle(.secondary)
            Text(path).textSelection(.enabled).lineLimit(1).truncationMode(.middle)
            Button("Open") { service.openFolder(path) }
        }
    }
}
