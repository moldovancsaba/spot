import SwiftUI

final class SpotAppLifecycleDelegate: NSObject, NSApplicationDelegate {
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        true
    }
}

enum SpotAppearanceMode: String, CaseIterable, Identifiable {
    case system
    case light
    case dark

    var id: String { rawValue }

    var label: String {
        switch self {
        case .system: "System"
        case .light: "Light"
        case .dark: "Dark"
        }
    }

    var colorScheme: ColorScheme? {
        switch self {
        case .system: nil
        case .light: .light
        case .dark: .dark
        }
    }
}

@main
struct SpotDesktopApp: App {
    @NSApplicationDelegateAdaptor(SpotAppLifecycleDelegate.self) private var lifecycleDelegate
    @StateObject private var service = SpotCoreService()
    @AppStorage("spotAppearanceMode") private var appearanceMode = SpotAppearanceMode.system.rawValue

    var body: some Scene {
        Window("{spot}", id: "workspace") {
            SpotWorkspaceView(service: service)
                .preferredColorScheme(currentAppearance.colorScheme)
                // reading only: the 24/7 worker runs on its own, with or without this window
                .task { service.startMonitoring() }
        }
        .defaultSize(width: 1220, height: 860)

        Settings {
            SpotSettingsView(service: service)
                .preferredColorScheme(currentAppearance.colorScheme)
        }
        .commands {
            CommandGroup(replacing: .appInfo) {
                Button("About {spot}") {
                    NSApp.orderFrontStandardAboutPanel(nil)
                }
            }
            CommandGroup(after: .appInfo) {
                Button("Show Workspace") {
                    service.navigate(to: .dashboard)
                    NSApp.activate(ignoringOtherApps: true)
                }
                .keyboardShortcut("1", modifiers: [.command, .shift])

                Button("Show Control Center") {
                    service.navigate(to: .control)
                    NSApp.activate(ignoringOtherApps: true)
                }
                .keyboardShortcut("2", modifiers: [.command, .shift])

                Button("Show Review Workspace") {
                    service.navigate(to: .review)
                    NSApp.activate(ignoringOtherApps: true)
                }
                .keyboardShortcut("3", modifiers: [.command, .shift])

                Button("Show Intake Workspace") {
                    service.navigate(to: .intake)
                    NSApp.activate(ignoringOtherApps: true)
                }
                .keyboardShortcut("4", modifiers: [.command, .shift])

                Button("Show Operations Workspace") {
                    service.navigate(to: .operations)
                    NSApp.activate(ignoringOtherApps: true)
                }
                .keyboardShortcut("5", modifiers: [.command, .shift])

                Button("Show Reports Workspace") {
                    service.navigate(to: .reports)
                    NSApp.activate(ignoringOtherApps: true)
                }
                .keyboardShortcut("6", modifiers: [.command, .shift])

                Button("Show Outputs Workspace") {
                    service.navigate(to: .outputs)
                    NSApp.activate(ignoringOtherApps: true)
                }
                .keyboardShortcut("7", modifiers: [.command, .shift])

                Button("Show Training Workspace") {
                    service.navigate(to: .training)
                    NSApp.activate(ignoringOtherApps: true)
                }
                .keyboardShortcut("8", modifiers: [.command, .shift])

                Button("Show Languages Workspace") {
                    service.navigate(to: .languages)
                    NSApp.activate(ignoringOtherApps: true)
                }
                .keyboardShortcut("9", modifiers: [.command, .shift])

                Divider()

                Button("Refresh Status") {
                    Task { await service.refreshRuntimeSnapshot() }
                }
                .keyboardShortcut("r", modifiers: [.command, .shift])

                Button("Pause Processing") {
                    Task { await service.pauseProcessing() }
                }

                Button("Resume Processing") {
                    Task { await service.resumeProcessing() }
                }

                Button("Restart {spot} service") {
                    Task { await service.restartService() }
                }

                Button("Start {spot} service") {
                    Task { await service.startService() }
                }

                Divider()

                Button("Add Sheet…") {
                    Task { await service.pickAndSubmitWorkbook() }
                }

                Button("Open Results Folder") {
                    service.openResultsFolder()
                }

                Button("Open Logs") {
                    service.openLogs()
                }
            }
        }
    }

    private var currentAppearance: SpotAppearanceMode {
        SpotAppearanceMode(rawValue: appearanceMode) ?? .system
    }
}
