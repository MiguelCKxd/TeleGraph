"""Races across events and delayed responses. Run the iOS Swift models on synthetic data."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


IOS = Path(__file__).resolve().parents[1] / "native/ios"


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Swift and Combine")
class AppleInterleavings(unittest.TestCase):
    def run_model(self, source):
        with tempfile.TemporaryDirectory() as directory:
            main = Path(directory) / "check.swift"
            exe = Path(directory) / "check"
            main.write_text(source)
            subprocess.run(["swiftc", "-parse-as-library", "-swift-version", "6", main, "-o", exe],
                           check=True, timeout=90)
            subprocess.run([exe], check=True, timeout=20)

    def test_download_attempt_and_owner(self):
        client = (IOS / 'TGClient.swift').read_text().split('public enum TGClientError:', 1)[0]
        model = (IOS / 'App/TGDownloads.swift').read_text().split('// MARK: Classic')[0]
        model = model.replace('import SwiftUI', 'import Combine')
        controls = ''.join(
            f'    func download{name}(id: JSONValue, account: JSONValue, attempt: JSONValue) '
            'async throws -> JSONValue { .null }\n'
            for name in ['Pause', 'Resume', 'Dismiss', 'Cancel', 'Delete']
        )
        src = client + r"""
public struct TGMessage { let id: Int64=3, filename: String?="test.jpg" }
enum TGHaptics { static func success(){}; static func error(){} }
func job(_ attempt: Int,_ revision: Int,_ state: String) -> JSONValue {
    ["id":"J","account":"A","peer":1,"message_id":3,"name":"test.jpg","state":.string(state),
     "attempt":.number(Double(attempt)),"revision":.number(Double(revision))]
}
func event(_ attempt: Int,_ revision: Int,_ state: String) -> JSONValue {
    ["account":"A","revision":.number(Double(revision)),"items":[job(attempt,revision,state)]]
}
@MainActor final class TGStore {
    enum Stage { case ready }
    var stage=Stage.ready, locked=false, account:String?="A", revision=1, toast:String?
    var client:TGStore { self }
    func t(_ text:String)->String { text }
    var records=[String](), active=1
    var deferred:CheckedContinuation<JSONValue,Never>?
    func downloadStart(peer: JSONValue, id: JSONValue, account: JSONValue, name: JSONValue?) async throws -> JSONValue {
        await withCheckedContinuation { deferred=$0 }
    }
    func downloadOpen(id: JSONValue, action: JSONValue, account: JSONValue, attempt: JSONValue?) async throws -> JSONValue {
        precondition(attempt?.int == Int64(active))
        records.append("\(account.string!)/\(active)/\(action.string!)")
        throw CancellationError()
    }
    func downloadRetry(id: JSONValue, account: JSONValue, attempt: JSONValue) async throws -> JSONValue {
        active=2
        return job(2,3,"queued")
    }
    func downloadStatus(account: JSONValue) async throws -> JSONValue { .null }
"""+controls+'}\n'+model+r"""
@main struct Report {
    @MainActor static func trial(_ retry: Bool) async -> [String] {
        let store=TGStore(), model=TGDownloads(store:store)
        let task=Task { await model.start(peer:1,message:TGMessage(),action:"save_gallery") }
        while store.deferred == nil { await Task.yield() }
        if retry {
            model.update(event(1,2,"failed"))
            await model.control(model.items[0],"retry")
        }
        let ready=event(store.active,4,"ready")
        model.update(ready)
        store.deferred?.resume(returning:job(1,1,"queued"))
        await task.value
        model.update(ready)
        for _ in 0..<20 { await Task.yield() }
        return store.records
    }
    @MainActor static func main() async {
        let control=await trial(false), stale=await trial(true)
        precondition(control == ["A/1/save_gallery"] && stale.isEmpty)
        let store=TGStore(), model=TGDownloads(store:store)
        model.update(event(1,1,"ready"))
        let old=model.items[0]
        store.account="B"; store.revision += 1
        model.follow()
        await model.open(old,"file")
        await model.control(old,"retry")
        precondition(store.records.isEmpty && store.active == 1)
        store.account="A"; store.revision += 1
        model.update(event(2,3,"ready"))
        await model.open(old,"file")
        await model.control(old,"retry")
        precondition(store.records.isEmpty && store.active == 1)
    }
}
"""
        self.run_model(src)

    def test_account_list_and_archive(self):
        client = (IOS / 'TGClient.swift').read_text().split('public enum TGClientError:', 1)[0]
        model = (IOS / 'App/TGChats.swift').read_text()

        def take(left, right):
            start = model.index(left)
            return model[start:model.index(right, start)]

        def method(left):
            return take(left, '\n    }\n') + '\n    }\n'

        list_methods = (
            take('    private var wanted:', '    /// Follows the store:')
            + take('    private static func peer(_ chat:', '\n') + '\n'
            + method('    @discardableResult\n    private func act(')
            + method('    public func pin(')
            + method('    func adoptFolders(_ value:')
            + method('    private func adoptFolders(_ list:')
            + method('    public func loadArchived()')
            + method('    public func closeArchive()')
            + method('    private nonisolated static func readRows(')
            + method('    private func loadRows(').replace('private func', 'func')
        )
        src = client + r"""
public struct TGDraftEmoji:Hashable,Sendable {
    static func placed(_ v:JSONValue?, in text:String)->[Self] { [] }
}
public struct TGChat:Equatable,Sendable {
    var id:Int64, name:String, pinFolder:Int64?=nil, pinned=false, archived=false, date:Int64?=nil
    init(_ id:Int64, _ text:String, _ folder:Int64?=nil){self.id=id; self.name=text; self.pinFolder=folder}
    init?(_ row:JSONValue) { guard let id=row["id"]?.int, let title=row["name"]?.string else {return nil}; self.init(id,title); self.archived=row["archived"]?.bool ?? false; self.pinned=row["pinned"]?.bool ?? false }
    static func list(_ v:JSONValue?)->[Self] { v?.array?.compactMap { TGChat($0) } ?? [] }
}
struct Palette { func apply(_ value:TGChat)->TGChat{value} }
enum TGHaptics { static func error(){} }
@MainActor final class Fixture {
    var account:String?="A", home=true, toast:String?=nil, peerPalette=Palette()
    var waiting:CheckedContinuation<JSONValue,Never>?
    func t(_ text:String)->String{text}
    func failureText(_ err:Error)->String? {nil}
    func folderPin(folder:JSONValue,peer:JSONValue,account:JSONValue,pinned:JSONValue) async throws -> JSONValue {
        await withCheckedContinuation { waiting=$0 }
    }
    func pinChat(peer:JSONValue,pinned:JSONValue) async throws -> JSONValue {.null}
    func archived() async throws -> JSONValue { await withCheckedContinuation { waiting=$0 } }
    func chats() async throws -> JSONValue { await withCheckedContinuation { waiting=$0 } }
    func wait() async { while waiting == nil { await Task.yield() } }
    func release(_ response:JSONValue) { waiting?.resume(returning:response); waiting=nil }
}
"""+take('public struct TGFolder:', '/// A message found')+r"""
@MainActor final class ListModel {
    var store=Fixture()
    var api:Fixture {store}
    var account:String?="A", folders=[TGFolder](), folderDraft:[Int64]?, folder:Int64?, canMoveAllChats=false
    var archiveGeneration=0, initialRows=[Int64:TGChat]()
    var folderVersion=0, liveChanges=0, loadGeneration=0, loaded=false, archiveFailed=false, archiveQuery=""
    var archiveRefresh:Task<Void,Never>?, chats=[TGChat](), archived:[TGChat]?
    var heldNew=[Int64:TGChat](), orderHeld=false
    func hold(_ value:TGChat,new:Bool){}
    func checkUnreadFilter(){}
    func restoreFolderIfKept(){}
    func load(_ owner:String) async {}
""" + list_methods + r"""
    struct Event { var type="chat"; var data:JSONValue }
    func live(_ event: Event)->Bool {
"""+take('        if event.type == "chats" ||','        switch event.type')+"""
        switch event.type {
"""+take('        case "chat_patch":\n            // A chat changed','        default:')+r"""
        default: break
        }
        return true
    }
}
@main struct Report {
    @MainActor static func main() async {
        let model=ListModel(), api=model.store
        model.adoptFolders([["id":22,"title":"A"]])
        let first=Task { await model.pin(TGChat(1,"a",22),true) }
        await api.wait()
        api.account="B"; model.account="B"; model.folders=[]; model.folderVersion += 1; model.loadGeneration += 1
        model.adoptFolders([["id":9,"title":"B"]])
        precondition(model.folders.map(\.id) == [9])
        api.release([["id":22,"title":"A","pins":[1]]])
        await first.value
        precondition(model.folders.map(\.id) == [9])
        let updated=Task { await model.pin(TGChat(1,"a",9),true) }
        await api.wait()
        model.adoptFolders([["id":17,"title":"actualizada"]])
        api.release([["id":9,"title":"B","pins":[1]]])
        await updated.value
        precondition(model.folders.map(\.id) == [17])
        let second=Task { await model.loadArchived() }
        await api.wait()
        model.closeArchive()
        precondition(model.archived == nil)
        api.release([["id":7,"name":"antigua"]])
        await second.value
        precondition(model.archived == nil && !model.archiveFailed)
        for prior in [false,true] {
            model.loaded=prior
            model.chats=prior ? [TGChat(7,"anterior")]:[]
            let third=Task { await model.loadRows("B", generation:model.loadGeneration) }
            await api.wait()
            _=model.live(.init(data:["id":7,"name":"nuevo"]))
            precondition(model.chats.map(\.name) == ["nuevo"])
            api.release([["id":7,"name":"antiguo"],["id":8,"name":"otra"]])
            await third.value
            precondition(model.chats.map(\.name) == (prior ? ["nuevo"] : ["nuevo","otra"]))
        }
        model.loaded=false
        model.chats=[]
        let refresh=Task { await model.loadRows("B", generation:model.loadGeneration) }
        await api.wait()
        _=model.live(.init(data:["id":7,"name":"archivado","archived":true]))
        _=model.live(.init(data:["id":8,"name":"nuevo"]))
        _=model.live(.init(type:"chat_patch",data:["id":10,"name":"parche"]))
        api.release([["id":9,"name":"fijo","pinned":true],["id":7,"name":"antiguo"],["id":10,"name":"viejo"]])
        await refresh.value
        precondition(model.chats.map(\.name) == ["fijo","nuevo","parche"])
    }
}
"""
        self.run_model(src)
