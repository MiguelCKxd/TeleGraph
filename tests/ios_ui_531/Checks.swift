// Hosted by tools/ios_qa_531.py in a fresh iPhone or iPad simulator. The generated
// constants refer only to this run's synthetic, loopback-only PreviewCore.
import XCTest

final class Checks: XCTestCase {
    @MainActor private func launch() -> XCUIApplication {
        continueAfterFailure = false
        let app = XCUIApplication(bundleIdentifier: previewBundle)
        app.launchArguments = previewArguments
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 10))
        return app
    }

    @MainActor private func button(_ app: XCUIApplication, _ label: String) -> XCUIElement {
        let button = app.buttons.matching(NSPredicate(format: "label CONTAINS[c] %@", label)).firstMatch
        XCTAssertTrue(button.waitForExistence(timeout: 10), "Missing button \(label)")
        return button
    }

    // Navigation bars and tab bars can retain an off-screen accessibility
    // element during presentation. Always touch the control in the active layer.
    @MainActor private func visible(_ app: XCUIApplication, _ label: String) throws -> XCUIElement {
        let options = app.buttons.matching(identifier: label)
        XCTAssertTrue(options.firstMatch.waitForExistence(timeout: 8))
        return try XCTUnwrap(options.allElementsBoundByIndex.first { $0.isHittable }, "No visible button for \(label)")
    }

    // A profile used to keep the main thread in layout for up to 46 seconds.
    // Time only the tap and idle transition, excluding app launch and discovery.
    @MainActor private func openProfile(_ control: XCUIElement) {
        let start = ProcessInfo.processInfo.systemUptime
        control.tap()
        let seconds = ProcessInfo.processInfo.systemUptime - start
        print("Profile transition including XCTest wait: \(seconds) s")
        XCTAssertLessThan(seconds, 10)
    }

    @MainActor func testTopicDraft() {
        let app = launch()
        defer { app.terminate() }
        button(app, "Comunidad TeleGraph").tap()
        let notices = button(app, "Avisos")
        XCTAssertTrue(notices.label.localizedCaseInsensitiveContains("Borrador"), notices.label)
        button(app, "General").tap()
        let editor = app.textViews.firstMatch
        XCTAssertTrue(editor.waitForExistence(timeout: 8))
        let warning = app.staticTexts["draft.localOnly"]
        XCTAssertFalse(warning.exists)
        editor.tap()
        editor.typeText("local")
        XCTAssertTrue(warning.waitForExistence(timeout: 8))
        XCTAssertEqual(editor.value as? String, "local")
        editor.typeText(" editable")
        XCTAssertTrue(warning.waitForNonExistence(timeout: 8))
        XCTAssertEqual(editor.value as? String, "local editable")
        app.navigationBars.buttons["BackButton"].tap()
        button(app, "Avisos").tap()
        XCTAssertTrue(warning.waitForExistence(timeout: 8))
        XCTAssertTrue(editor.waitForExistence(timeout: 8))
        XCTAssertFalse((editor.value as? String ?? "").contains("editable"))
        XCTAssertEqual(app.state, .runningForeground)
    }

    @MainActor func testAddressLimit() {
        let app = launch()
        defer { app.terminate() }
        button(app, "Mensajes guardados").tap()
        let avatar = app.buttons["saved.avatar"]
        XCTAssertTrue(avatar.waitForExistence(timeout: 8))
        avatar.tap()
        let location = app.buttons["business.location"]
        // SwiftUI materializes this row only after scrolling on smaller phones.
        if !location.waitForExistence(timeout: 2) { app.swipeUp() }
        XCTAssertTrue(location.waitForExistence(timeout: 8))
        if !location.isHittable { app.swipeUp() }
        location.tap()
        let field = app.textFields["business.address"]
        XCTAssertTrue(field.waitForExistence(timeout: 8))
        XCTAssertEqual(field.value as? String, "Calle Mayor")
        field.tap()
        field.typeText(String(repeating: "a", count: 97 - "Calle Mayor".count))
        let limit = app.descendants(matching: .any)["business.address.limit"]
        let save = app.buttons["business.save"]
        XCTAssertTrue(limit.waitForExistence(timeout: 8))
        XCTAssertEqual((field.value as? String)?.unicodeScalars.count, 97)
        XCTAssertTrue(save.exists)
        XCTAssertFalse(save.isEnabled)
        field.typeText(XCUIKeyboardKey.delete.rawValue)
        XCTAssertTrue(limit.waitForNonExistence(timeout: 8))
        XCTAssertEqual((field.value as? String)?.unicodeScalars.count, 96)
        XCTAssertTrue(save.isEnabled)
        XCTAssertEqual(app.state, .runningForeground)
    }

    @MainActor func testCalendarReturn() throws {
        let app = launch()
        defer { app.terminate() }
        button(app, "Mensajes guardados").tap()
        let avatar = app.buttons["saved.avatar"]
        XCTAssertTrue(avatar.waitForExistence(timeout: 8))
        openProfile(avatar)
        let longLabel = app.buttons["Añadir por nombre de usuario"].firstMatch
        XCTAssertTrue(longLabel.waitForExistence(timeout: 5))
        XCTAssertTrue(longLabel.isHittable)
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = "Acciones"
        shot.lifetime = .keepAlways
        add(shot)
        let calendar = app.buttons["telegram.calendar"]
        if !calendar.waitForExistence(timeout: 2) || !calendar.isHittable { app.swipeUp() }
        XCTAssertTrue(calendar.waitForExistence(timeout: 8))
        calendar.tap()
        let day = button(app, "2025-08-08")
        day.tap()
        XCTAssertTrue(app.staticTexts["Playa de prueba"].waitForExistence(timeout: 8))
        try visible(app, "Volver").tap()
        XCTAssertTrue(day.waitForExistence(timeout: 8))
        try visible(app, "Cerrar").tap()
        XCTAssertTrue(calendar.waitForExistence(timeout: 8))
        let back = app.navigationBars.buttons["BackButton"].firstMatch
        XCTAssertTrue(back.waitForExistence(timeout: 5))
        back.tap()
        XCTAssertTrue(avatar.waitForExistence(timeout: 5))
        XCTAssertTrue(app.textViews.firstMatch.waitForExistence(timeout: 5))
        openProfile(avatar)
        if !calendar.waitForExistence(timeout: 2) || !calendar.isHittable { app.swipeUp() }
        XCTAssertTrue(calendar.waitForExistence(timeout: 8))
        XCTAssertTrue(calendar.isHittable)
    }

    @MainActor func testPublicSearchCancel() throws {
        let app = launch()
        defer { app.terminate() }
        _ = button(app, "Mensajes guardados")
        try visible(app, "Buscar").tap()
        let posts = app.segmentedControls["global.scope"].buttons.element(boundBy: 1)
        XCTAssertTrue(posts.waitForExistence(timeout: 8))
        posts.tap()
        let field = app.textFields["telegram.field.query"]
        XCTAssertTrue(field.waitForExistence(timeout: 8))
        field.tap()
        field.typeText("viajes")
        let paid = app.buttons["telegram.action.post_paid"]
        XCTAssertFalse(paid.exists)
        app.buttons["telegram.action.post_results"].tap()
        XCTAssertTrue(paid.waitForExistence(timeout: 8))
        paid.tap()
        let prompt = app.alerts.firstMatch
        XCTAssertTrue(prompt.waitForExistence(timeout: 8))
        prompt.buttons["Cancelar"].tap()
        XCTAssertTrue(prompt.waitForNonExistence(timeout: 8))
        XCTAssertTrue(paid.exists)
        try visible(app, "Volver").tap()
        XCTAssertTrue(field.waitForExistence(timeout: 8))
        XCTAssertEqual(field.value as? String, "viajes")
        try visible(app, "Cerrar").tap()
        XCTAssertTrue(posts.waitForExistence(timeout: 8))
    }

    @MainActor func testMentionAndIdentity() throws {
        let app = launch()
        defer { app.terminate() }
        button(app, "Equipo TeleGraph").tap()
        let badge = app.buttons["mentions.next"]
        XCTAssertTrue(badge.waitForExistence(timeout: 8))
        button(app, "Enviar como").tap()
        XCTAssertTrue(app.staticTexts["Perfil de prueba"].waitForExistence(timeout: 8))
        try visible(app, "Cerrar").tap()
        XCTAssertTrue(badge.waitForExistence(timeout: 8))
    }

    @MainActor func testAdminAndStats() throws {
        let app = launch()
        defer { app.terminate() }
        button(app, "Equipo TeleGraph").tap()
        let heading = app.navigationBars.buttons.matching(NSPredicate(format: "label CONTAINS[c] 'Equipo TeleGraph'")).firstMatch
        XCTAssertTrue(heading.waitForExistence(timeout: 8))
        openProfile(heading)
        let admin = app.buttons["telegram.admin"]
        if !admin.waitForExistence(timeout: 2) || !admin.isHittable { app.swipeUp() }
        XCTAssertTrue(admin.waitForExistence(timeout: 8))
        admin.tap()
        button(app, "Solicitudes de prueba").tap()
        XCTAssertTrue(app.staticTexts["Sin solicitudes"].waitForExistence(timeout: 8))
        try visible(app, "Cerrar").tap()
        let stats = app.buttons["telegram.stats"]
        // A taller grid can move the row just outside the lazy profile list.
        if !stats.waitForExistence(timeout: 2) || !stats.isHittable { app.swipeUp() }
        XCTAssertTrue(stats.waitForExistence(timeout: 8))
        XCTAssertTrue(stats.isHittable)
        stats.tap()
        XCTAssertTrue(app.staticTexts["Resumen de prueba"].waitForExistence(timeout: 8))
    }

    @MainActor func testPrivacyAndBusiness() throws {
        let app = launch()
        defer { app.terminate() }
        _ = button(app, "Mensajes guardados")
        try visible(app, "Ajustes").tap()
        let tabs = app.scrollViews.containing(.button, identifier: "Apariencia").firstMatch
        XCTAssertTrue(tabs.waitForExistence(timeout: 8))
        if tabs.frame.width < 600 {
            let from = tabs.coordinate(withNormalizedOffset: CGVector(dx: 0.78, dy: 0.5))
            let to = tabs.coordinate(withNormalizedOffset: CGVector(dx: 0.22, dy: 0.5))
            from.press(forDuration: 0.1, thenDragTo: to, withVelocity: .slow, thenHoldForDuration: 0.25)
        }
        try visible(app, "Cuenta").tap()
        let privacy = app.buttons["telegram.privacy"]
        XCTAssertTrue(privacy.waitForExistence(timeout: 8))
        privacy.tap()
        button(app, "Sitios conectados").tap()
        button(app, "example.invalid").tap()
        let prompt = app.alerts.firstMatch
        XCTAssertTrue(prompt.waitForExistence(timeout: 8))
        prompt.buttons["Cancelar"].tap()
        XCTAssertTrue(prompt.waitForNonExistence(timeout: 8))
        try visible(app, "Cerrar").tap()
        app.buttons["telegram.business"].tap()
        XCTAssertTrue(app.staticTexts["Atajos de prueba"].waitForExistence(timeout: 8))
        try visible(app, "Cerrar").tap()
        app.buttons["telegram.stories"].tap()
        XCTAssertTrue(app.staticTexts["Álbum de prueba"].waitForExistence(timeout: 8))
    }
}
