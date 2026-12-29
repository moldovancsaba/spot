import SwiftUI

struct SpotLiveProcessStripView: View {
    @ObservedObject var service: SpotCoreService

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("LIVE RUN")
                    .font(.headline)
                    .tracking(1.2)
                    .foregroundStyle(.teal)
                Spacer()
                if let job = service.activeJob {
                    Text(job.name + (service.currentBatch.map { " · \($0.name)" } ?? ""))
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                        .truncationMode(.middle)
                        .textSelection(.enabled)
                }
            }

            if let job = service.activeJob {
                LazyVGrid(columns: compactColumns, spacing: 10) {
                    compactMetric(
                        title: "State",
                        value: service.stateLabel,
                        detail: "\(job.language) · 24/7 service",
                        tint: SpotFormat.stateTint(service.stateLabel)
                    )
                    compactMetric(
                        title: job.isRejudging ? "Live version" : "Processed",
                        value: SpotFormat.int(job.displayProcessed),
                        detail: "of \(SpotFormat.int(job.totalRows))",
                        tint: .primary
                    )
                    compactMetric(
                        title: "Progress",
                        value: SpotFormat.percent(job.progressPercent),
                        detail: SpotFormat.eta(job.etaSeconds),
                        tint: .primary
                    )
                    compactMetric(
                        title: "Avg sec/row",
                        value: SpotFormat.seconds(job.secondsPerRow),
                        detail: SpotFormat.delta(current: job.history.secondsPerRow.last, baseline: job.secondsPerRow,
                                                 against: "latest 10 min"),
                        tint: SpotFormat.deviationTint(current: job.history.secondsPerRow.last, baseline: job.secondsPerRow)
                    )
                    compactMetric(
                        title: "Dispute rate",
                        value: SpotFormat.share(job.counts.verdict("dispute"), of: job.counts.compared),
                        detail: latestShare(job.history.disputeShare),
                        tint: .primary
                    )
                    compactMetric(
                        title: "Antisemitic rate",
                        value: SpotFormat.share(job.counts.antisemitic, of: job.counts.judged),
                        detail: latestShare(job.history.antisemiticShare),
                        tint: .primary
                    )
                }
            } else {
                Text("No job yet. The strip will fill when {spot} receives a sheet.")
                    .foregroundStyle(.secondary)
            }
        }
        .padding(18)
        .background(Color(NSColor.windowBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 24))
    }

    private func latestShare(_ series: [Double]) -> String {
        guard let last = series.last else { return "History building" }
        return "latest 10 min: \(SpotFormat.percent(last * 100, digits: 1))"
    }

    private var compactColumns: [GridItem] {
        Array(repeating: GridItem(.flexible(minimum: 120), spacing: 10), count: 6)
    }

    @ViewBuilder
    private func compactMetric(title: String, value: String, detail: String, tint: Color) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title.uppercased())
                .font(.caption)
                .fontWeight(.semibold)
                .foregroundStyle(.secondary)
            Text(value)
                .font(.system(size: 20, weight: .bold, design: .default))
                .foregroundStyle(tint)
                .lineLimit(1)
                .minimumScaleFactor(0.75)
            if !detail.isEmpty {
                Text(detail)
                    .font(.caption)
                    .foregroundStyle(tint == .primary ? .secondary : tint.opacity(0.9))
                    .lineLimit(2)
                    .minimumScaleFactor(0.8)
            }
        }
        .frame(maxWidth: .infinity, minHeight: 82, alignment: .leading)
        .padding(12)
        .background(Color(NSColor.controlBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 18))
    }
}
