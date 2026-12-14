import SwiftUI

struct SpotArtifactWorkspaceView: View {
    @ObservedObject var service: SpotCoreService

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Run Operations And Artifacts")
                        .font(.title2)
                        .fontWeight(.semibold)
                    Text(service.batchDetail.map { "Managing \($0.name) (\($0.batchID))" } ?? "No batch selected")
                        .foregroundStyle(.secondary)
                        .textSelection(.enabled)
                }
                Spacer()
                Button("Refresh Run") { Task { await service.refreshRuntimeSnapshot(); await service.loadBatchDetail() } }
            }

            if let job = service.activeJob {
                GroupBox("Batches of \(job.name)") {
                    VStack(alignment: .leading, spacing: 12) {
                        Picker("Batch", selection: Binding(get: { service.operationsBatchID },
                                                           set: { service.openBatch($0) })) {
                            ForEach(job.parts.filter { $0.batchID != nil }) { part in
                                Text("\(part.label) · \(SpotFormat.outcome(part.outcome))")
                                    .tag(part.batchID ?? "")
                            }
                        }
                        .pickerStyle(.menu)
                        .frame(maxWidth: 520)
                        SpotSegmentMap(parts: job.parts) { service.openBatch($0) }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
            }

            GroupBox("Lifecycle Controls") {
                VStack(alignment: .leading, spacing: 10) {
                    HStack {
                        Button("Pause") { Task { await service.pauseProcessing() } }
                            .disabled(!service.canPause || service.busy)
                        Button("Resume") { Task { await service.resumeProcessing() } }
                            .disabled(!service.canResume || service.busy)
                        Button("Restart Service") { Task { await service.restartService() } }
                            .disabled(!service.serviceRunning || service.busy)
                    }
                    HStack {
                        Picker("Another round over", selection: $service.roundSelector) {
                            ForEach(service.roundChoices, id: \.key) { choice in
                                Text(choice.title).tag(choice.key)
                            }
                        }
                        .pickerStyle(.menu)
                        .frame(maxWidth: 360)
                        Toggle("Ask the model again", isOn: $service.roundFresh)
                            .help("Off: identical posts reuse their saved answers")
                        Button("Plan Round") { Task { await service.planRound() } }
                            .disabled(service.operationsBatchID.isEmpty || service.busy)
                    }
                    Text("A new round never changes or deletes earlier answers. The newest answer per row is delivered. Rounds are logged in the training log.")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }

            if let detail = service.batchDetail {
                GroupBox("Automatic checks (these take the place of a human sign-off)") {
                    VStack(alignment: .leading, spacing: 8) {
                        if let round = detail.rounds.first(where: { !$0.checks.isEmpty }) {
                            Text("Round \(round.round): " + (round.delivered == true ? "passed, delivered" : "failed, held"))
                                .fontWeight(.semibold)
                                .foregroundStyle(round.delivered == true ? .green : .orange)
                            ForEach(round.checks) { check in
                                HStack(alignment: .firstTextBaseline) {
                                    Image(systemName: icon(check.status))
                                        .foregroundStyle(check.status == "fail" ? .orange : (check.status == "pass" ? .green : .secondary))
                                    Text(check.label ?? check.name.replacingOccurrences(of: "_", with: " "))
                                        .frame(width: 300, alignment: .leading)
                                    Text(check.detail).foregroundStyle(.secondary).lineLimit(3)
                                }
                            }
                        } else {
                            Text("No round of this batch has finished yet. The same limits are watched while it runs.")
                                .foregroundStyle(.secondary)
                        }
                    }
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }

                GroupBox("Rounds") {
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(detail.rounds) { round in
                            VStack(alignment: .leading, spacing: 4) {
                                Text("Round \(round.round) · \(round.selector)\(round.fresh ? " · model asked again" : "") · \(SpotFormat.outcome(round.status))")
                                    .fontWeight(.semibold)
                                Text("\(round.done) done · \(round.failed) failed · \(round.pending) pending · planned \(SpotFormat.date(round.createdAt))")
                                    .foregroundStyle(.secondary)
                                ForEach(Array(round.events.filter { $0.kind != "round_status" && $0.kind != "round_created" }.enumerated()), id: \.offset) { _, event in
                                    Text("\(SpotFormat.date(event.at)) · \(SpotFormat.outcome(event.kind)): \(event.detail)")
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                            }
                        }
                    }
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
            }

            GroupBox("Artifacts") {
                if (service.batchDetail?.artifacts ?? []).isEmpty {
                    ContentUnavailableView(
                        "No artifacts yet",
                        systemImage: "folder",
                        description: Text("Result sheets, their automatic checks and the received copy appear here.")
                    )
                } else {
                    VStack(spacing: 8) {
                        ForEach(service.batchDetail?.artifacts ?? []) { artifact in
                            HStack {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(artifact.name)
                                        .font(.headline)
                                    Text(artifact.purpose)
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                    Text(artifact.path)
                                        .font(.caption2)
                                        .foregroundStyle(.secondary)
                                        .lineLimit(1)
                                        .truncationMode(.middle)
                                }
                                Spacer()
                                Text(ByteCountFormatter.string(fromByteCount: Int64(artifact.bytes), countStyle: .file))
                                    .foregroundStyle(.secondary)
                                Button("Show") { service.reveal(artifact.path) }
                                Button("Open") { service.openFile(artifact.path) }
                            }
                            .padding(.vertical, 4)
                        }
                    }
                }
            }

            Spacer()
        }
        .padding(24)
        .frame(minWidth: 980, minHeight: 720)
        .task(id: service.operationsBatchID) { await service.loadBatchDetail() }
    }

    private func icon(_ status: String) -> String {
        switch status {
        case "pass": "checkmark.circle.fill"
        case "fail": "exclamationmark.triangle.fill"
        default: "minus.circle"
        }
    }
}
