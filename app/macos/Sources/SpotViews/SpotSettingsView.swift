import SwiftUI

struct SpotSettingsView: View {
    @AppStorage("spotAppearanceMode") private var appearanceMode = SpotAppearanceMode.system.rawValue
    @ObservedObject var service: SpotCoreService

    var body: some View {
        Form {
            Picker("Appearance", selection: $appearanceMode) {
                ForEach(SpotAppearanceMode.allCases) { mode in
                    Text(mode.label).tag(mode.rawValue)
                }
            }
            Section("Local runtime") {
                LabeledContent("Mode", value: "24/7 launch agent \(SpotCoreService.serviceName)")
                LabeledContent("Worker", value: service.serviceRunning ? "Running" : "Not running")
                LabeledContent("Model", value: service.snapshot?.model.name ?? "-")
                LabeledContent("Project folder") {
                    HStack(spacing: 8) {
                        Text(service.repoPath).lineLimit(1).truncationMode(.middle).textSelection(.enabled)
                        Button("Choose…") { Task { await service.chooseRepoFolder() } }
                        if service.repoPath != SpotCoreService.bundledRepoPath {
                            Button("Reset") { Task { await service.resetRepoPath() } }
                        }
                    }
                }
                Text("Saved in ~/.config/spot/app.json so moving the checkout does not require rebuilding the app.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Section("Sovereignty & backups") {
                HStack(spacing: 12) {
                    Button("Save Database Backup") { Task { await service.runDatabaseBackup() } }
                        .disabled(service.busy)
                    Button("Export Knowledge Archive (.zip)") { Task { await service.runExportKnowledge() } }
                        .disabled(service.busy)
                }
                Text("Knowledge archives include language packs, prompts, notes, reference sets, training log, lessons "
                     + "and model register with SHA-256 fingerprints — never any client post text.")
                    .font(.caption).foregroundStyle(.secondary)
                if !service.settingsMessage.isEmpty {
                    Text(service.settingsMessage)
                        .font(.callout)
                        .foregroundStyle(service.settingsIsError ? Color.orange : Color.green)
                        .textSelection(.enabled)
                }
            }
            Section("Folders") {
                if let folders = service.snapshot?.folders {
                    path("Box", folders.box)
                    path("Inbox", folders.inbox)
                    path("Backlog", folders.backlog)
                    path("Results", folders.out)
                    path("Held", folders.held)
                    path("Database and copies", folders.data)
                    path("Logs", folders.logs)
                }
            }
            Text("The model, prompt and limits are fixed to the tested version. Changing them holds every result until a new test passes, so they are not settings here.")
                .font(.caption)
                .foregroundStyle(.secondary)
        }
        .formStyle(.grouped)
        .padding(20)
        .frame(minWidth: 760, minHeight: 560)
    }

    private func path(_ title: String, _ value: String) -> some View {
        LabeledContent(title) {
            HStack {
                Text(value).lineLimit(1).truncationMode(.middle).textSelection(.enabled)
                Button("Open") { service.openFolder(value) }
            }
        }
    }
}
