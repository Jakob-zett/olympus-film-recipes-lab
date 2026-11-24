// SPDX-License-Identifier: MIT
// One fixed, read-only PTP query. No session, media, settings or vendor APIs.
import Foundation
import ImageCaptureCore

enum ProbeError: Error { case malformed, truncated, oversized, wrongModel }
struct Cursor {
    let bytes: [UInt8]
    var offset = 0
    mutating func word(_ count: Int) throws -> UInt32 {
        guard offset + count <= bytes.count else { throw ProbeError.truncated }
        var result: UInt32 = 0
        for j in 0..<count { result |= UInt32(bytes[offset + j]) << (8 * j) }
        offset += count
        return result
    }
    mutating func string() throws -> String {
        let count = Int(try word(1))
        if count == 0 { return "" }
        let end = offset + count * 2
        guard end <= bytes.count else { throw ProbeError.truncated }
        guard bytes[end - 2] == 0, bytes[end - 1] == 0,
              let text = String(bytes: bytes[offset..<(end - 2)], encoding: .utf16LittleEndian)
        else { throw ProbeError.malformed }
        offset = end
        return text
    }
    mutating func array() throws -> [UInt16] {
        let count = Int(try word(4))
        guard count <= 4096 else { throw ProbeError.oversized }
        return try (0..<count).map { _ in UInt16(try word(2)) }
    }
}
func normalized(_ name: String) -> String {
    name.uppercased().filter { $0.isLetter || $0.isNumber }
}
func isTarget(_ name: String) -> Bool {
    ["EM10MARKII", "OLYMPUSEM10MARKII", "OMDEM10MARKII"].contains(normalized(name))
}
func header(_ data: Data) -> (type: UInt32, code: UInt32, transaction: UInt32)? {
    guard data.count >= 12, data.count <= 65536 else { return nil }
    var c = Cursor(bytes: [UInt8](data))
    guard let length = try? c.word(4), Int(length) == data.count,
          let type = try? c.word(2), let code = try? c.word(2),
          let transaction = try? c.word(4) else { return nil }
    return (type, code, transaction)
}
func responseHeader(_ data: Data) -> Bool {
    guard data.count <= 32, (data.count - 12) % 4 == 0,
          let h = header(data) else { return false }
    return h.type == 3
}
func deviceInfo(_ first: Data, _ second: Data) throws -> [String: Any] {
    guard first.count <= 65536, second.count <= 65536 else { throw ProbeError.oversized }
    // SDK callback parameter descriptions vary. Require one unambiguous response.
    let firstResponse = responseHeader(first), secondResponse = responseHeader(second)
    guard firstResponse != secondResponse else { throw ProbeError.malformed }
    let response = firstResponse ? first : second
    var dataset = firstResponse ? second : first
    guard let reply = header(response), reply.code == 0x2001 else { throw ProbeError.malformed }
    if let h = header(dataset), h.type == 2 {
        guard h.code == 0x1001, h.transaction == reply.transaction else { throw ProbeError.malformed }
        dataset = Data(dataset.dropFirst(12))
    }
    var c = Cursor(bytes: [UInt8](dataset))
    let standardVersion = try c.word(2)
    _ = try c.word(4); _ = try c.word(2); _ = try c.string(); _ = try c.word(2)
    let operations = try c.array()
    for _ in 0..<4 { _ = try c.array() }
    let maker = try c.string(), model = try c.string(), version = try c.string()
    _ = try c.string() // Consume and discard the serial number.
    guard c.offset == c.bytes.count, isTarget(model) else { throw ProbeError.wrongModel }
    return [
        "manufacturer": maker, "model": model, "deviceVersion": version,
        "standardVersion": standardVersion,
        "operationCodes": operations.map { String(format: "0x%04x", Int($0)) },
        "firmware_identity_verified": false, "serial_number_recorded": false
    ]
}
func json(_ object: [String: Any]) -> String {
    String(data: try! JSONSerialization.data(withJSONObject: object, options: [.sortedKeys]),
           encoding: .utf8)!
}
let fixedCommand = Data([12, 0, 0, 0, 1, 0, 1, 16, 0, 0, 0, 0])
final class Browser: NSObject, ICDeviceBrowserDelegate {
    let query: Bool
    let discoveryDeadline = Date().addingTimeInterval(10)
    var queryDeadline: Date?
    var target: ICCameraDevice?
    var browser: ICDeviceBrowser?
    var sent = false, completed = false
    var status: Int32 = 0
    init(query: Bool) { self.query = query }
    func finish(_ report: [String: Any], status: Int32 = 0) {
        guard !completed else { return }
        completed = true
        self.status = status
        print(json(report))
        browser?.stop()
    }
    func checkTimeout() {
        let deadline = queryDeadline ?? discoveryDeadline
        if Date() >= deadline {
            finish(["error": sent ? "device_info_timeout" : "target_not_discovered",
                    "application_ptp_commands_requested": sent ? ["0x1001"] : [],
                    "session_open_requested": false], status: 2)
        }
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didAdd device: ICDevice, moreComing: Bool) {
        guard !completed, !sent, let camera = device as? ICCameraDevice,
              camera.usbVendorID == 0x07b4, isTarget(camera.name ?? "") else { return }
        let capable = camera.capabilities.contains(ICDeviceCapability.cameraDeviceCanAcceptPTPCommands.rawValue)
        let identity: [String: Any] = [
            "name": camera.name ?? "", "productKind": camera.productKind ?? "",
            "transportType": camera.transportType ?? "",
            "usbVendorID": camera.usbVendorID, "usbProductID": camera.usbProductID,
            "ptp_passthrough_advertised": capable, "session_open_requested": false
        ]
        guard query else { finish(identity); return }
        guard camera.usbProductID == 0x012f, capable else {
            finish(["error": "target_mtp_ptp_not_available", "identity": identity], status: 2)
            return
        }
        target = camera
        sent = true
        queryDeadline = Date().addingTimeInterval(15)
        camera.requestSendPTPCommand(fixedCommand, outData: nil) { first, second, error in
            DispatchQueue.main.async {
                guard !self.completed else { return }
                if let error = error as NSError? {
                    self.finish(["error": "framework_ptp_error", "error_domain": error.domain,
                                 "error_code": error.code,
                                 "application_ptp_commands_requested": ["0x1001"],
                                 "session_open_requested": false], status: 2)
                    return
                }
                do {
                    self.finish(["identity": identity, "device_info": try deviceInfo(first, second),
                                 "application_ptp_commands_requested": ["0x1001"],
                                 "session_open_requested": false])
                } catch {
                    self.finish(["error": "unqualified_device_info_response",
                                 "callback_byte_counts": [first.count, second.count],
                                 "application_ptp_commands_requested": ["0x1001"],
                                 "session_open_requested": false], status: 2)
                }
            }
        }
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didRemove device: ICDevice, moreGoing: Bool) {}
}
func selfTest() throws {
    func pack(_ value: UInt32, _ count: Int) -> Data {
        Data((0..<count).map { UInt8((value >> (8 * $0)) & 255) })
    }
    func string(_ text: String) -> Data {
        let units = Array(text.utf16) + [0]
        return Data([UInt8(units.count)]) + units.reduce(into: Data()) { $0 += pack(UInt32($1), 2) }
    }
    let response = pack(12, 4) + pack(3, 2) + pack(0x2001, 2) + pack(0, 4)
    var data = pack(100, 2) + pack(0, 4) + pack(1, 2) + string("") + pack(0, 2)
    data += pack(1, 4) + pack(0x1001, 2)
    for _ in 0..<4 { data += pack(0, 4) }
    data += string("OLYMPUS") + string("E-M10MarkII") + string("TEST-ONLY") + string("SECRET-SERIAL")
    let full = pack(UInt32(data.count + 12), 4) + pack(2, 2) + pack(0x1001, 2) + pack(0, 4) + data
    for pair in [(response, data), (data, response), (response, full), (full, response)] {
        let result = try deviceInfo(pair.0, pair.1)
        precondition(result["deviceVersion"] as? String == "TEST-ONLY")
        precondition(!json(result).contains("SECRET-SERIAL"))
    }
    var rejections = 0
    for length in 0..<data.count {
        do { _ = try deviceInfo(response, Data(data.prefix(length))) }
        catch { rejections += 1 }
    }
    precondition(rejections == data.count)
    precondition(isTarget("E-M10MarkII") && !isTarget("E-M10MarkIII"))
    do { _ = try deviceInfo(response, response); preconditionFailure("ambiguous response accepted") }
    catch { }
    print(json(["self_test": "passed", "positive_formats": 4,
                "truncated_inputs_rejected": rejections, "serial_redaction": true,
                "device_api_called": false]))
}
let arguments = Array(CommandLine.arguments.dropFirst())
if arguments == ["--self-test"] {
    do { try selfTest() } catch { fputs("Self-test failed\n", stderr); exit(2) }
} else if arguments.isEmpty || arguments == ["--get-device-info"] {
    let delegate = Browser(query: !arguments.isEmpty)
    let browser = ICDeviceBrowser()
    delegate.browser = browser; browser.delegate = delegate
    browser.browsedDeviceTypeMask = ICDeviceTypeMask(rawValue: 0x101)!
    browser.start()
    while !delegate.completed {
        delegate.checkTimeout()
        if !delegate.completed { _ = RunLoop.main.run(mode: .default, before: Date().addingTimeInterval(0.1)) }
    }
    exit(delegate.status)
} else {
    fputs("Usage: e120-usb-device-info [--self-test | --get-device-info]\n", stderr)
    exit(2)
}
