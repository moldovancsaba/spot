import SwiftUI

// Words, numbers and colours used by several screens, so they always say the same thing the same way.

enum SpotFormat {
    static func int(_ value: Int?) -> String {
        guard let value else { return "-" }
        return value.formatted(.number.grouping(.automatic))
    }

    static func percent(_ value: Double?, digits: Int = 2) -> String {
        guard let value else { return "-" }
        return String(format: "%.\(digits)f%%", value)
    }

    static func share(_ part: Int, of whole: Int) -> String {
        whole > 0 ? percent(100 * Double(part) / Double(whole), digits: 1) : "-"
    }

    static func seconds(_ value: Double?) -> String {
        guard let value else { return "-" }
        return String(format: "%.2f s", value)
    }

    static func duration(_ seconds: Int?) -> String {
        guard let seconds else { return "-" }
        if seconds < 60 { return "\(seconds)s" }
        if seconds < 3600 { return "\(seconds / 60)m \(seconds % 60)s" }
        if seconds < 172_800 { return "\(seconds / 3600)h \((seconds % 3600) / 60)m" }
        return "\(seconds / 86400)d \((seconds % 86400) / 3600)h"
    }

    static func eta(_ seconds: Int?) -> String {
        guard let seconds, seconds > 0 else { return "Estimated time remaining unavailable" }
        return "ETA \(duration(seconds))"
    }

    static func date(_ epoch: Int?) -> String {
        guard let epoch else { return "-" }
        return Date(timeIntervalSince1970: TimeInterval(epoch)).formatted(date: .abbreviated, time: .shortened)
    }

    static func ago(_ epoch: Int) -> String {
        let delta = max(Int(Date().timeIntervalSince1970) - epoch, 0)
        if delta < 60 { return "\(delta)s ago" }
        if delta < 3600 { return "\(delta / 60)m ago" }
        if delta < 86400 { return "\(delta / 3600)h ago" }
        return "\(delta / 86400)d ago"
    }

    /// "47.1% above the job average", or nothing to compare with.
    static func delta(current: Double?, baseline: Double?, against: String = "vs job average") -> String {
        guard let current, let baseline, baseline > 0 else { return "Job average unavailable" }
        let change = 100 * (current - baseline) / baseline
        return "\(change > 0 ? "+" : "")\(String(format: "%.1f", change))% \(against)"
    }

    static func deviationTint(current: Double?, baseline: Double?) -> Color {
        guard let current, let baseline, baseline > 0 else { return .primary }
        let ratio = (current - baseline) / baseline
        if ratio > 0.05 { return .orange }
        if ratio < -0.05 { return .teal }
        return .primary
    }

    static func stateTint(_ state: String) -> Color {
        switch state.uppercased() {
        case "PROCESSING", "RUNNING": .teal
        case "PAUSED", "PAUSING", "WAITING": .yellow
        case "FAULT", "NOT RUNNING", "STOPPED EARLY", "STOPPED_EARLY", "HELD", "BLOCKED", "ATTENTION": .orange
        case "COMPLETE", "DELIVERED": .green
        case "HELD FOR RELEASE", "HELD_FOR_RELEASE": .blue
        default: .primary
        }
    }

    static func outcome(_ value: String) -> String { value.replacingOccurrences(of: "_", with: " ") }

    /// "p8-hu6-2b19840c6a67" -> "p8-hu6": the fingerprint at the end is for the evidence, not for people.
    static func shortVersion(_ value: String?) -> String {
        guard let value, !value.isEmpty else { return "-" }
        var parts = value.split(separator: "-")
        if parts.count > 1, let last = parts.last, last.count == 12, last.allSatisfy(\.isHexDigit) {
            parts.removeLast()
        }
        return parts.joined(separator: "-")
    }

    static func verdict(_ value: String) -> String {
        switch value {
        case "confirm": "Agrees"
        case "dispute": "Disputes"
        case "unsure": "Unsure"
        case "no_flag": "No category from them"
        case "not_assessed": "Not assessed"
        default: value
        }
    }

    static func verdictTint(_ value: String) -> Color {
        switch value {
        case "confirm": .green
        case "dispute": .orange
        case "unsure": .yellow
        default: .secondary
        }
    }

    static func disputeType(_ value: String?) -> String {
        switch value {
        case "their_flag_antisemitic_we_say_clean": "They flagged it · SPOT says not antisemitic"
        case "their_flag_clean_we_say_antisemitic": "They say not antisemitic · SPOT says it is"
        case "both_antisemitic_different_category": "Both antisemitic · different category"
        case .some(let other): other
        case .none: ""
        }
    }

    static func supportTint(_ level: String) -> Color {
        switch level {
        case "strong": .green
        case "mixed": .yellow
        case "weak": .orange
        default: .secondary
        }
    }

    static func note(_ code: String) -> String {
        switch code {
        case "MODEL_UNSURE": "The model said it was not sure"
        case "QUOTE_NOT_FOUND_IN_POST": "The quote is not in the post: do not use it as evidence"
        case "THEIR_FLAG_NOT_RECOGNISED": "Their flag was not recognised"
        case "QUOTE_JOINS_SEPARATE_PASSAGES": "The quote joins separate passages of the post"
        case "QUOTE_REPLACED_BY_EXACT_TEXT_OF_POST": "The quote was replaced by the post's own words"
        case "QUOTE_IGNORES_COPIED_HASHTAG_LABEL": "A copied “hashtag” label was ignored when matching the quote"
        case "EXPLANATION_SHORTENED_FROM_LONG_REASONING": "The explanation was shortened; the category did not change"
        case "STRUCTURAL_ANTISEMITISM_READ_AS_LATENT": "Their “Structural Antisemitism” was read as Latent"
        case "EMPTY_TEXT": "The post is empty"
        case "POST_TOO_LONG": "The post is too long to judge without cutting it"
        case "INVALID_CHARACTERS": "The post holds characters that cannot be read"
        default: code.replacingOccurrences(of: "_", with: " ").capitalized
        }
    }
}

struct SpotChip: View {
    let text: String
    var tint: Color = .primary

    var body: some View {
        Text(text)
            .foregroundStyle(tint)
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
            .background(Color(NSColor.controlBackgroundColor))
            .clipShape(Capsule())
    }
}

struct SpotSectionTitle: View {
    let title: String
    var detail = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.headline)
                .tracking(1.5)
                .foregroundStyle(.teal)
            if !detail.isEmpty {
                Text(detail)
                    .font(.title3)
                    .foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

/// One small square per batch of a job, in sheet order: the whole job at a glance.
struct SpotSegmentMap: View {
    let parts: [SpotJobPart]
    let open: (String) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            let without = parts.filter { $0.kind == "without_category" }
            if without.isEmpty || without.count == parts.count {
                grid(parts)
            } else {
                Text("Rows with their category, checked first").font(.caption).foregroundStyle(.secondary)
                grid(parts.filter { $0.kind != "without_category" })
                Text("Rows without a category, checked after them").font(.caption).foregroundStyle(.secondary)
                grid(without)
            }
            HStack(spacing: 14) {
                legend("delivered", .green)
                legend("being checked", .teal)
                legend("waiting", Color.gray.opacity(0.35))
                legend("delivered, judged again", Color.green.opacity(0.4))
                legend("held until released", .blue)
                legend("held for a fault or stopped", .orange)
            }
            .font(.caption)
            .foregroundStyle(.secondary)
        }
    }

    private func grid(_ shown: [SpotJobPart]) -> some View {
        LazyVGrid(columns: [GridItem(.adaptive(minimum: 18, maximum: 18), spacing: 5)], alignment: .leading, spacing: 5) {
            ForEach(shown) { part in
                Button {
                    if let batch = part.batchID { open(batch) }
                } label: {
                    RoundedRectangle(cornerRadius: 4)
                        .fill(fill(part))
                        .frame(width: 18, height: 18)
                }
                .buttonStyle(.plain)
                .help(hint(part))
                .accessibilityLabel(hint(part))
            }
        }
    }

    private func fill(_ part: SpotJobPart) -> Color {
        switch part.outcome {
        case "delivered": .green
        case "running", "finishing": .teal
        case "paused": .yellow
        case "held_for_release": .blue
        case "held", "stopped_early", "blocked": .orange
        default: part.deliveredRound == nil ? Color.gray.opacity(0.35) : Color.green.opacity(0.4)
        }
    }

    private func hint(_ part: SpotJobPart) -> String {
        "\(part.label): \(SpotFormat.outcome(part.outcome))"
            + (part.batchID == nil ? "" : ", \(part.done) of \(part.rows) done")
            + (part.deliveredRound.map { part.outcome == "delivered" ? "" : "; delivered in round \($0)" } ?? "")
    }

    private func legend(_ text: String, _ color: Color) -> some View {
        HStack(spacing: 5) {
            RoundedRectangle(cornerRadius: 3).fill(color).frame(width: 10, height: 10)
            Text(text)
        }
    }
}
