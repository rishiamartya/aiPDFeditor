import Cocoa
import WebKit

class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {

    var window: NSWindow!
    var webView: WKWebView!
    var server: Process?
    var attempts = 0


    let project = FileManager.default.urls(
        for: .applicationSupportDirectory,
        in: .userDomainMask
    )[0].appendingPathComponent("aiPDFeditor").path
    let address = URL(string: "http://127.0.0.1:8080")!

    func applicationDidFinishLaunching(_ notification: Notification) {

        if let iconURL = Bundle.main.url(
            forResource: "AppIcon",
            withExtension: "icns"
        ), let icon = NSImage(contentsOf: iconURL) {
            NSApp.applicationIconImage = icon
        }


        let configuration = WKWebViewConfiguration()
        webView = WKWebView(frame: .zero, configuration: configuration)
        webView.navigationDelegate = self
        webView.uiDelegate = self

        window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 1400, height: 900),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )

        window.title = "aiPDFeditor"
        window.contentView = webView
        window.center()
        window.makeKeyAndOrderFront(nil)

        webView.loadHTMLString(
            """
            <html><body style="font-family:-apple-system;
            text-align:center;padding-top:20vh">
            <h1>aiPDFeditor</h1>
            <p>Starting PDF editing engine...</p>
            </body></html>
            """,
            baseURL: nil
        )

        startServer()
        waitForServer()

        NSApp.activate(ignoringOtherApps: true)
    }


    func startServer() {
        let process = Process()

        guard let resources = Bundle.main.resourceURL else {
            showError("Application resources not found.")
            return
        }

        do {
            try FileManager.default.createDirectory(
                atPath: project,
                withIntermediateDirectories: true,
                attributes: nil
            )

            process.executableURL = resources
                .appendingPathComponent("backend")
                .appendingPathComponent("aiPDFengine")

            process.currentDirectoryURL =
                URL(fileURLWithPath: project)

            var environment = ProcessInfo.processInfo.environment

            environment["TESSDATA_PREFIX"] = resources
                .appendingPathComponent("tessdata").path

            process.environment = environment

            try process.run()
            server = process

        } catch {
            showError(error.localizedDescription)
        }
    }

    func waitForServer() {
        URLSession.shared.dataTask(with: address) { _, response, _ in
            DispatchQueue.main.async {
                if let http = response as? HTTPURLResponse,
                   http.statusCode == 200 {
                    self.webView.load(URLRequest(url: self.address))
                } else {
                    self.attempts += 1

                    if self.attempts < 60 {
                        DispatchQueue.main.asyncAfter(deadline: .now() + 1) {
                            self.waitForServer()
                        }
                    } else {
                        self.showError("PDF engine could not start.")
                    }
                }
            }
        }.resume()
    }

    func showError(_ message: String) {
        let alert = NSAlert()
        alert.messageText = "aiPDFeditor"
        alert.informativeText = message
        alert.runModal()
    }

    func webView(
        _ webView: WKWebView,
        runOpenPanelWith parameters: WKOpenPanelParameters,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping ([URL]?) -> Void
    ) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.canChooseFiles = true
        panel.canChooseDirectories = false

        panel.begin { response in
            completionHandler(response == .OK ? panel.urls : nil)
        }
    }

    func webView(
        _ webView: WKWebView,
        navigationResponse: WKNavigationResponse,
        didBecome download: WKDownload
    ) {
        download.delegate = self
    }

    func webView(
        _ webView: WKWebView,
        navigationAction: WKNavigationAction,
        didBecome download: WKDownload
    ) {
        download.delegate = self
    }

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
    ) {
        decisionHandler(
            navigationAction.shouldPerformDownload ? .download : .allow
        )
    }

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationResponse: WKNavigationResponse,
        decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void
    ) {
        let response = navigationResponse.response as? HTTPURLResponse
        let disposition = response?.value(forHTTPHeaderField: "Content-Disposition") ?? ""

        decisionHandler(
            disposition.lowercased().contains("attachment")
            || !navigationResponse.canShowMIMEType
            ? .download : .allow
        )
    }

    func applicationShouldTerminateAfterLastWindowClosed(
        _ sender: NSApplication
    ) -> Bool {
        true
    }

    func applicationWillTerminate(_ notification: Notification) {
        if let process = server, process.isRunning {
            process.terminate()
        }
    }
}

extension AppDelegate: WKDownloadDelegate {

    func download(
        _ download: WKDownload,
        decideDestinationUsing response: URLResponse,
        suggestedFilename: String,
        completionHandler: @escaping (URL?) -> Void
    ) {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = suggestedFilename

        panel.begin { result in
            completionHandler(result == .OK ? panel.url : nil)
        }
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
