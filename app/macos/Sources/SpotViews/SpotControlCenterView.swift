import AppKit
import SwiftUI

struct SpotControlCenterView: View {
    @ObservedObject var service: SpotCoreService

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Text("Control Center")
                .font(.title2)
                .fontWeight(.semibold)

            GroupBox("Runtime Controls") {
                VStack(alignment: .leading, spacing: 10) {
                    HStack {
                        Button("Refresh Status") { Task { await service.refreshRuntimeSnapshot() } }
                        Button(service.checkingHealth ? "Checking…" : "Run Health Check") {
                            Task { await service.runHealthCheck() }
                        }
                        .disabled(service.checkingHealth)
                        Button("Pause") { Task { await service.pauseProcessing() } }
                            .disabled(!service.canPause || service.busy)
                        Button("Resume") { Task { await service.resumeProcessing() } }
                            .disabled(!service.canResume || service.busy)
                        Button("Restart Service") { Task { await service.restartService() } }
                            .disabled(!service.serviceRunning || service.busy)
                        Button("Start Service") { Task { await service.startService() } }
                            .disabled(service.serviceRunning || service.busy)
                    }
                    HStack {
                        Button("Open Results Folder") { service.openResultsFolder() }
                        Button("Open Held Folder") { service.openHeldFolder() }
                        Button("Open Logs") { service.openLogs() }
                        Button("Open Memory Log") { service.openMemoryLog() }
                        Button("Open Intake") { service.navigate(to: .intake) }
                        Button("Open Operations") { service.navigate(to: .operations) }
                        Button("Open Review") { service.navigate(to: .review) }
                            .disabled(service.activeJob == nil)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }

            GroupBox("Current Summary") {
                VStack(alignment: .leading, spacing: 8) {
                    Text(service.stateExplanation)
                    Text("Mode: 24/7 launch agent \(SpotCoreService.serviceName), model on this Mac only")
                        .foregroundStyle(.secondary)
                    Text("Run State: \(service.stateLabel)")
                    if let job = service.activeJob {
                        Text("Job: \(job.name)")
                        Text("Progress: \(SpotFormat.int(job.displayProcessed)) of \(SpotFormat.int(job.totalRows)) rows (\(SpotFormat.percent(job.progressPercent)))")
                        Text("Batches: \(job.displayDeliveredBatches) delivered, \(job.partsRunning) in work, \(job.partsQueued) queued, \(job.partsHeldForRelease ?? 0) held until released, \(job.partsProblem) held for a fault or stopped")
                        Text((job.hasTheirCategories ? "Disputed: \(SpotFormat.int(job.counts.verdict("dispute"))) · " : "No categories from the sender · ")
                             + "SPOT not sure: \(SpotFormat.int(job.counts.unsure))")
                    }
                    if let batch = service.currentBatch {
                        Text("Batch in work: \(batch.name), round \(batch.round), \(batch.done)/\(batch.total) rows"
                             + (batch.version.map { ", \(SpotFormat.shortVersion($0))" } ?? ""))
                    }
                    if let at = service.lastRefreshAt {
                        Text("Last read \(at.formatted(date: .omitted, time: .standard))")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                }
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
            }

            GroupBox("Health Check") {
                VStack(alignment: .leading, spacing: 8) {
                    if let report = service.healthReport {
                        Text(report.ok ? "All checks passed" : "A check failed")
                            .fontWeight(.semibold)
                            .foregroundStyle(report.ok ? .green : .orange)
                        ForEach(report.checks) { check in
                            HStack(alignment: .firstTextBaseline) {
                                Image(systemName: check.ok ? "checkmark.circle.fill" : "exclamationmark.triangle.fill")
                                    .foregroundStyle(check.ok ? .green : .orange)
                                Text(check.name)
                                Spacer()
                                Text(check.detail).foregroundStyle(.secondary).lineLimit(2)
                            }
                        }
                    } else {
                        Text("Press Run Health Check: model server, tested model and prompt, worker, pause, old services, disk and backlog.")
                            .foregroundStyle(.secondary)
                    }
                }
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
            }

            Spacer()
        }
        .padding(24)
        .frame(minWidth: 760, minHeight: 520)
    }
}
