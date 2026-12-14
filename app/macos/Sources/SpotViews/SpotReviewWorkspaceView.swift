import SwiftUI

/// Every checked row of a job, with the evidence behind each decision. It reads only: {spot} is fully
/// humanless, so nothing here changes or overrides a decision.
struct SpotReviewWorkspaceView: View {
    @ObservedObject var service: SpotCoreService

    private static let views: [(String, String)] = [
        ("all", "All checked rows"), ("disputes", "Disputes"),
        ("they_flag_we_clean", "They flagged · SPOT says not antisemitic"),
        ("they_clean_we_flag", "They say not antisemitic · SPOT says it is"),
        ("other_category", "Different antisemitic category"), ("agree", "Agrees"),
        ("unsure", "Unsure about their flag"), ("spot_unsure", "SPOT not sure (with or without their flag)"),
        ("antisemitic", "SPOT says antisemitic"), ("quote_not_found", "Quote not found in post"),
        ("no_category", "No category from them"),
        ("no_category_antisemitic", "No category from them · SPOT says antisemitic"),
        ("not_assessed", "Not assessed"),
    ]

    var body: some View {
        HSplitView {
            list
                .frame(minWidth: 400, idealWidth: 470)
                .padding(20)
            ScrollView {
                inspector.padding(20)
            }
            .frame(minWidth: 560)
        }
        .frame(minWidth: 1000, minHeight: 700)
        .task(id: service.selectedJobID) { await service.loadRows() }
    }

    private var list: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Review")
                        .font(.title2)
                        .fontWeight(.semibold)
                    Text(service.activeJob.map { "\($0.name) · \(SpotFormat.int($0.processed)) of \(SpotFormat.int($0.totalRows)) rows checked" } ?? "No job yet")
                        .foregroundStyle(.secondary)
                        .lineLimit(2)
                }
                Spacer()
                Button("Refresh Rows") { Task { await service.loadRows() } }
            }

            if service.pickerJobs.count > 1 {
                Picker("Job", selection: Binding(get: { service.selectedJobID }, set: { service.selectJob($0) })) {
                    ForEach(service.pickerJobs) { job in Text(job.name).tag(job.id) }
                }
            }
            Picker("Show", selection: Binding(get: { service.rowView }, set: { value in
                service.rowView = value
                Task { await service.loadRows(resetOffset: true) }
            })) {
                ForEach(Self.views, id: \.0) { key, title in
                    Text(title + (service.rowsPage.map { " (\(SpotFormat.int($0.viewCounts[key] ?? 0)))" } ?? "")).tag(key)
                }
            }
            HStack {
                Picker("Their flag", selection: Binding(get: { service.rowTheirFlag }, set: { value in
                    service.rowTheirFlag = value
                    Task { await service.loadRows(resetOffset: true) }
                })) {
                    Text("Any").tag("")
                    ForEach(service.rowsPage?.theirOptions ?? [], id: \.self) { Text($0).tag($0) }
                }
                Picker("Test support", selection: Binding(get: { service.rowSupport }, set: { value in
                    service.rowSupport = value
                    Task { await service.loadRows(resetOffset: true) }
                })) {
                    Text("Any").tag("")
                    ForEach(["strong", "mixed", "weak", "not measured", "SPOT unsure"], id: \.self) { Text($0).tag($0) }
                }
            }
            HStack {
                Picker("Version", selection: Binding(get: { service.rowVersion }, set: { value in
                    service.rowVersion = value
                    Task { await service.loadRows(resetOffset: true) }
                })) {
                    Text("Any version").tag("")
                    ForEach(service.rowsPage?.versionOptions ?? [], id: \.self) { v in
                        Text(SpotFormat.shortVersion(v)).tag(v)
                    }
                }
                Picker("SPOT category", selection: Binding(get: { service.rowCategory }, set: { value in
                    service.rowCategory = value
                    Task { await service.loadRows(resetOffset: true) }
                })) {
                    Text("Any category").tag("")
                    ForEach(service.rowsPage?.categoryOptions ?? [], id: \.self) { Text($0).tag($0) }
                }
            }
            HStack {
                TextField("Search post text or item number", text: $service.rowSearch)
                    .textFieldStyle(.roundedBorder)
                    .onSubmit { Task { await service.loadRows(resetOffset: true) } }
                Button("Search") { Task { await service.loadRows(resetOffset: true) } }
            }

            HStack {
                Button("Previous") { Task { await service.changeRowPage(-1) } }
                    .disabled(service.rowOffset == 0)
                if let page = service.rowsPage {
                    Text(page.total == 0 ? "0 rows" : "\(SpotFormat.int(page.offset + 1))–\(SpotFormat.int(page.offset + page.rows.count)) of \(SpotFormat.int(page.total))")
                        .font(.caption)
                }
                Button("Next") { Task { await service.changeRowPage(1) } }
                    .disabled(service.rowOffset + 100 >= (service.rowsPage?.total ?? 0))
                if service.loadingRows { ProgressView().controlSize(.small) }
            }
            if !service.rowsMessage.isEmpty {
                Text(service.rowsMessage).foregroundStyle(.orange).textSelection(.enabled)
            }

            if let rows = service.rowsPage?.rows, !rows.isEmpty {
                List(rows, selection: Binding(get: { service.selectedRowID }, set: { id in
                    if let row = rows.first(where: { $0.id == id }) { Task { await service.openRow(row) } }
                })) { row in
                    rowCell(row).tag(row.id)
                }
                .listStyle(.sidebar)
            } else if service.rowsPage == nil {
                // not loaded yet: say so, never "no rows"
                ContentUnavailableView {
                    Label(service.loadingRows ? "Loading rows…" : "Rows not loaded", systemImage: "list.bullet")
                } description: {
                    Text(service.loadingRows ? "Reading the job's checked rows." : "The rows are read when this page opens.")
                } actions: {
                    if !service.loadingRows { Button("Load Rows") { Task { await service.loadRows() } } }
                }
            } else {
                ContentUnavailableView("No rows to show", systemImage: "checkmark.seal",
                                       description: Text("No checked row matches these filters."))
            }
        }
        .frame(maxHeight: .infinity, alignment: .top)
    }

    private func rowCell(_ row: SpotRowSummary) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text("Row \(SpotFormat.int(row.position))")
                    .font(.headline)
                Text("item \(row.itemID)")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
                Text(SpotFormat.verdict(row.verdict))
                    .fontWeight(.semibold)
                    .foregroundStyle(SpotFormat.verdictTint(row.verdict))
            }
            Text("Their flag: \(row.theirFlag) → SPOT: \(row.category ?? "no decision")"
                 + (row.version.map { " · \(SpotFormat.shortVersion($0))" } ?? ""))
            HStack(spacing: 8) {
                if !row.support.isEmpty {
                    Text("test support: \(row.support)")
                        .font(.caption)
                        .foregroundStyle(SpotFormat.supportTint(row.support))
                }
                if row.quoteFound == 0 {
                    Text("quote not found").font(.caption).foregroundStyle(.orange)
                }
            }
            Text(row.excerpt)
                .font(.caption)
                .foregroundStyle(.secondary)
                .lineLimit(2)
        }
        .padding(.vertical, 4)
    }

    @ViewBuilder
    private var inspector: some View {
        if let detail = service.rowDetail {
            VStack(alignment: .leading, spacing: 18) {
                HStack {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Item \(detail.itemID)")
                            .font(.title2)
                            .fontWeight(.semibold)
                        Text("\(detail.batchName) · sheet row \(detail.rowNo)")
                            .foregroundStyle(.secondary)
                            .textSelection(.enabled)
                    }
                    Spacer()
                    if let file = detail.deliveredFile {
                        Button("Show Result File") { service.reveal(file) }
                    }
                }

                if let answer = detail.answers.first {
                    GroupBox("Their flag against SPOT") {
                        Grid(alignment: .leading, horizontalSpacing: 16, verticalSpacing: 8) {
                            line("Their flag", detail.theirRaw.isEmpty ? "(none)" : detail.theirRaw)
                            line("SPOT category", answer.category ?? "no decision")
                            line("Verdict", SpotFormat.verdict(answer.verdict)
                                + (answer.disputeType == nil ? "" : " — " + SpotFormat.disputeType(answer.disputeType)))
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                }

                GroupBox("Post") {
                    Text(highlighted(detail.text, quote: detail.answers.first?.quoteFound == 1 ? detail.answers.first?.quote : nil))
                        .textSelection(.enabled)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }

                if let answer = detail.answers.first {
                    GroupBox("Evidence") {
                        VStack(alignment: .leading, spacing: 10) {
                            if let quote = answer.quote, !quote.isEmpty {
                                Text("Quote: “\(quote)”").textSelection(.enabled)
                                Text(answer.quoteFound == 1 ? "Found in the post (highlighted above)"
                                                            : "Not found in the post: do not use it as evidence")
                                    .foregroundStyle(answer.quoteFound == 1 ? .green : .orange)
                            }
                            if let reason = answer.reason, !reason.isEmpty {
                                Text(reason).textSelection(.enabled)
                            }
                            ForEach(answer.notes, id: \.self) { code in
                                Text("• " + SpotFormat.note(code)).foregroundStyle(.secondary)
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }

                    if !answer.support.isEmpty {
                        GroupBox("Test support — where to look first") {
                            VStack(alignment: .leading, spacing: 8) {
                                Text(answer.support)
                                    .fontWeight(.semibold)
                                    .foregroundStyle(SpotFormat.supportTint(answer.support))
                                Text(answer.supportEvidence)
                                Text(detail.testBasis).font(.caption).foregroundStyle(.secondary)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                        }
                    }
                }

                GroupBox("Rounds and traceability") {
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(detail.answers) { answer in
                            VStack(alignment: .leading, spacing: 3) {
                                Text("Round \(answer.round): \(SpotFormat.verdict(answer.verdict)) · \(answer.category ?? "no decision")")
                                    .fontWeight(.semibold)
                                Text("\(SpotFormat.date(answer.checkedAt)) · \(answer.model) \(answer.modelDigest) · prompt \(answer.promptVersion)")
                                Text((answer.reused ? "saved answer reused" : "model asked") + (answer.seconds.map { String(format: " · %.1f s", $0) } ?? "") + " · result \(answer.resultID)")
                            }
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        }
                        ForEach(detail.failures) { failure in
                            Text("Round \(failure.round): \(failure.status) after \(failure.attempts) tries — \(failure.error)")
                                .font(.caption)
                                .foregroundStyle(.orange)
                        }
                        if detail.answers.isEmpty && detail.failures.isEmpty {
                            Text("This row has not been checked yet.").foregroundStyle(.secondary)
                        }
                    }
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        } else {
            ContentUnavailableView("No row selected", systemImage: "doc.text.magnifyingglass",
                                   description: Text("Choose a row to see the post, their flag, SPOT's quote and reason, and every round."))
        }
    }

    private func line(_ label: String, _ value: String) -> some View {
        GridRow {
            Text(label).foregroundStyle(.secondary)
            Text(value).textSelection(.enabled)
        }
    }

    /// The post with SPOT's quote marked. A joined quote is marked passage by passage.
    private func highlighted(_ text: String, quote: String?) -> AttributedString {
        var result = AttributedString(text)
        guard let quote else { return result }
        let marks = CharacterSet(charactersIn: " \"'„“”«»‘’‚.[]()")
        let passages = quote.replacingOccurrences(of: "…", with: "...").components(separatedBy: "...")
            .map { $0.trimmingCharacters(in: marks) }
            .filter { $0.count >= 3 }
        for passage in passages {
            if let range = result.range(of: passage, options: .caseInsensitive) {
                result[range].backgroundColor = .yellow.opacity(0.35)
            }
        }
        return result
    }
}
