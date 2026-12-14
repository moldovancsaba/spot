import SwiftUI

struct SpotReportsWorkspaceView: View {
    @ObservedObject var service: SpotCoreService

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                HStack {
                    VStack(alignment: .leading) {
                        Text("Reports").font(.largeTitle).bold()
                        Text("The whole job: their flags against SPOT's answers, the test evidence, and every result file.")
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                    Button("Refresh reports") { Task { await service.loadReport() } }
                }
                if service.pickerJobs.count > 1 {
                    Picker("Job", selection: Binding(get: { service.selectedJobID }, set: { service.selectJob($0) })) {
                        ForEach(service.pickerJobs) { job in Text(job.name).tag(job.id) }
                    }
                }
                if let report = service.jobReport, report.jobID == service.activeJob?.id {
                    HStack(spacing: 14) {
                        Picker("Version", selection: Binding(get: { service.reportVersion }, set: { value in
                            service.reportVersion = value
                            Task { await service.loadReport() }
                        })) {
                            Text("All versions").tag("")
                            ForEach(report.versionOptions ?? [], id: \.self) { v in
                                Text(SpotFormat.shortVersion(v)).tag(v)
                            }
                        }
                        Picker("SPOT category", selection: Binding(get: { service.reportCategory }, set: { value in
                            service.reportCategory = value
                            Task { await service.loadReport() }
                        })) {
                            Text("All categories").tag("")
                            ForEach(report.categoryOptions ?? [], id: \.self) { c in Text(c).tag(c) }
                        }
                        if !service.reportVersion.isEmpty || !service.reportCategory.isEmpty {
                            Button("Clear Filter") {
                                service.reportVersion = ""
                                service.reportCategory = ""
                                Task { await service.loadReport() }
                            }
                        }
                    }
                    content(report)
                } else if !service.reportMessage.isEmpty {
                    ContentUnavailableView("The report could not be read", systemImage: "exclamationmark.triangle",
                                           description: Text(service.reportMessage))
                } else {
                    ContentUnavailableView(service.loadingReport ? "Reading the report…" : "No report yet",
                                           systemImage: "doc.text",
                                           description: Text(service.activeJob == nil ? "No job yet." : "It is read when this page opens."))
                }
            }
            .padding(16)
        }
        .task(id: service.selectedJobID) { await service.loadReport() }
    }

    @ViewBuilder
    private func content(_ report: SpotJobReport) -> some View {
        Text("\(report.name) · \(SpotFormat.int(report.processed)) rows checked so far")
            .font(.title3)
        LazyVGrid(columns: [GridItem(.adaptive(minimum: 180))], alignment: .leading, spacing: 16) {
            countCard("Checked posts", report.processed)
            if report.counts.hasTheirCategories {
                countCard("Agrees with their flag", report.counts.verdict("confirm"))
                countCard("Disputes their flag", report.counts.verdict("dispute"))
            }
            countCard("SPOT not sure", report.counts.unsure)
            countCard("Not assessed", report.counts.verdict("not_assessed"))
            countCard("SPOT says antisemitic", report.counts.antisemitic)
            countCard("Quote not found", report.counts.quoteNotFound)
            if report.counts.noCategory > 0 {
                countCard("No category from them", report.counts.noCategory)
                countCard("…of those, SPOT says antisemitic", report.counts.noCategoryAntisemitic)
            }
        }

        if report.counts.hasTheirCategories {
        GroupBox("Their flags against SPOT") {
            Grid(alignment: .leading, horizontalSpacing: 18, verticalSpacing: 8) {
                GridRow {
                    Text("Their flag"); Text("Rows"); Text("Agrees"); Text("Disputes"); Text("Unsure"); Text("What SPOT mostly chose")
                }
                .fontWeight(.semibold)
                Divider()
                ForEach(report.byTheirFlag) { line in
                    GridRow {
                        Text(line.theirFlag)
                        Text(SpotFormat.int(line.rows))
                        Text(SpotFormat.int(line.verdicts["confirm"] ?? 0))
                        Text(SpotFormat.int(line.verdicts["dispute"] ?? 0))
                        Text(SpotFormat.int(line.verdicts["unsure"] ?? 0))
                        Text(top(line.spotCategories)).foregroundStyle(.secondary)
                    }
                }
            }
            .textSelection(.enabled)
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }

        }
        HStack(alignment: .top, spacing: 20) {
            if report.counts.hasTheirCategories {
            GroupBox("Dispute types") {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(report.counts.disputeTypes.sorted { $0.value > $1.value }, id: \.key) { key, value in
                        HStack {
                            Text(SpotFormat.disputeType(key))
                            Spacer()
                            Text(SpotFormat.int(value)).fontWeight(.semibold)
                        }
                    }
                    Button("Open disputed rows") { service.openRows(job: report.jobID, view: "disputes") }
                }
                .padding(8)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            }
            GroupBox("SPOT's categories") {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(report.counts.categories.sorted { $0.value > $1.value }, id: \.key) { key, value in
                        HStack {
                            Text(key)
                            Spacer()
                            Text("\(SpotFormat.int(value)) · \(SpotFormat.share(value, of: report.counts.judged))")
                            Button("Review") {
                                service.openRows(job: report.jobID, view: "all",
                                                 version: service.reportVersion, category: key)
                            }
                            .buttonStyle(.link)
                        }
                    }
                }
                .padding(8)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        }

        GroupBox("Evaluation report") {
            VStack(alignment: .leading, spacing: 12) {
                Text(versionLine(report)).fontWeight(.semibold).help(report.liveVersion ?? "")
                if report.test.tested {
                    Text(report.test.basis).fontWeight(.semibold)
                    Text("Tested version \(SpotFormat.shortVersion(report.test.promptVersion)). \(report.test.evidence)")
                        .foregroundStyle(.secondary)
                } else {
                    Text("This language is not released yet: its groups are held, and no test figures apply. Its training is in the training log.")
                        .foregroundStyle(.secondary)
                }
                ForEach(report.test.tested ? ["kind of decision", "category SPOT chose"] : [], id: \.self) { group in
                    Text("By \(group)").font(.headline)
                    ForEach(report.test.figures.filter { $0.group == group }) { figure in
                        HStack {
                            Text(group == "kind of decision" ? decisionName(figure.name) : figure.name)
                            Spacer()
                            Text("reference agreed \(figure.agreed) of \(figure.cases)")
                            Text(figure.level)
                                .foregroundStyle(SpotFormat.supportTint(figure.level))
                                .frame(width: 60, alignment: .trailing)
                        }
                    }
                }
                Text("In this job: " + report.counts.support.sorted { $0.value > $1.value }
                    .map { "\($0.key) \(SpotFormat.int($0.value))" }.joined(separator: " · "))
                    .foregroundStyle(.secondary)
            }
            .textSelection(.enabled)
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }

        GroupBox("Result files") {
            VStack(alignment: .leading, spacing: 10) {
                if report.files.isEmpty {
                    Text("No result file yet. One is written when a batch finishes.").foregroundStyle(.secondary)
                }
                ForEach(report.files) { file in
                    HStack {
                        VStack(alignment: .leading) {
                            Text(file.name).font(.headline)
                            Text("Round \(file.round) · \(SpotFormat.date(file.at))" + (file.checksFailed.isEmpty ? " · all checks passed"
                                 : " · " + (file.reasons ?? file.checksFailed).joined(separator: "; ")))
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                        Spacer()
                        Text(file.delivered ? "delivered" : (file.hold == "release" ? "held until released" : "held"))
                            .foregroundStyle(file.delivered ? .green : (file.hold == "release" ? .blue : .orange))
                        Button("Show") { service.reveal(file.path) }
                        Button("Open") { service.openFile(file.path) }
                    }
                }
                Button("Open Results Folder") { service.openResultsFolder() }
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
        }

        Text("An automated AI assessment of another system's flags, not a final decision. “Agrees” does not prove either side is right.")
            .font(.caption)
            .foregroundStyle(.secondary)
        if !service.actionMessage.isEmpty { Text(service.actionMessage).foregroundStyle(.secondary) }
    }

    private func countCard(_ title: String, _ count: Int) -> some View {
        VStack(alignment: .leading, spacing: 8) { Text(title).foregroundStyle(.secondary); Text(SpotFormat.int(count)).font(.largeTitle).bold() }
            .padding(18).frame(maxWidth: .infinity, alignment: .leading)
            .background(.quaternary, in: RoundedRectangle(cornerRadius: 14))
    }

    private func top(_ categories: [String: Int]) -> String {
        categories.sorted { ($0.value, $1.key) > ($1.value, $0.key) }.prefix(2)
            .map { "\($0.key) \(SpotFormat.int($0.value))" }.joined(separator: ", ")
    }

    private func decisionName(_ key: String) -> String {
        key == "confirm" ? "Agrees with their flag" : SpotFormat.disputeType(key)
    }

    private func versionLine(_ report: SpotJobReport) -> String {
        guard let live = report.liveVersion else { return "Version unknown" }
        var text = "Live version \(SpotFormat.shortVersion(live)) gave the newest answer on \(SpotFormat.int(report.liveRows)) rows"
        if let older = report.olderRows, older > 0 { text += "; \(SpotFormat.int(older)) rows still have an older version's answer" }
        return text + "."
    }
}
