import CommonCrypto
import Foundation

// Hardware-accelerated AES-256-IGE for Telethon on iOS/iPadOS, where static
// _ssl.framework strips OpenSSL's AES_ige_encrypt symbol. Uses Apple's system
// CommonCrypto ECB primitive (ARMv8 AES instructions) with zero heap copies per block.
@_cdecl("tg_aes_ige_crypt")
public func tgAesIgeCrypt(
    _ input: UnsafePointer<UInt8>?,
    _ output: UnsafeMutablePointer<UInt8>?,
    _ length: Int,
    _ key: UnsafePointer<UInt8>?,
    _ keyLength: Int,
    _ iv: UnsafePointer<UInt8>?,
    _ encrypt: Int32
) -> Int32 {
    guard let input = input,
          let output = output,
          let key = key,
          let iv = iv,
          length >= 0,
          length % kCCBlockSizeAES128 == 0,
          (keyLength == kCCKeySizeAES256 || keyLength == kCCKeySizeAES128 || keyLength == kCCKeySizeAES192)
    else {
        return -1
    }
    if length == 0 {
        return 0
    }
    var cryptor: CCCryptorRef?
    let op = CCOperation(encrypt != 0 ? kCCEncrypt : kCCDecrypt)
    let status = CCCryptorCreate(
        op,
        CCAlgorithm(kCCAlgorithmAES),
        CCOptions(kCCOptionECBMode),
        key,
        keyLength,
        nil,
        &cryptor
    )
    guard status == kCCSuccess, let ref = cryptor else {
        return -2
    }
    defer { CCCryptorRelease(ref) }

    // iv1 = prev ciphertext (encrypt) or prev ciphertext (decrypt): iv[0..<16]
    // iv2 = prev plaintext (encrypt) or prev plaintext (decrypt): iv[16..<32]
    var iv1Lo = iv.withMemoryRebound(to: UInt64.self, capacity: 4) { $0[0] }
    var iv1Hi = iv.withMemoryRebound(to: UInt64.self, capacity: 4) { $0[1] }
    var iv2Lo = iv.withMemoryRebound(to: UInt64.self, capacity: 4) { $0[2] }
    var iv2Hi = iv.withMemoryRebound(to: UInt64.self, capacity: 4) { $0[3] }

    var blockIn = (UInt64(0), UInt64(0))
    var blockOut = (UInt64(0), UInt64(0))
    var moved: Int = 0
    let blocks = length / 16

    if encrypt != 0 {
        for idx in 0..<blocks {
            let offset = idx * 16
            var pLo: UInt64 = 0
            var pHi: UInt64 = 0
            memcpy(&pLo, input.advanced(by: offset), 8)
            memcpy(&pHi, input.advanced(by: offset + 8), 8)
            blockIn.0 = pLo ^ iv1Lo
            blockIn.1 = pHi ^ iv1Hi
            let rc = withUnsafePointer(to: &blockIn) { inPtr in
                withUnsafeMutablePointer(to: &blockOut) { outPtr in
                    CCCryptorUpdate(ref, inPtr, 16, outPtr, 16, &moved)
                }
            }
            if rc != kCCSuccess { return -3 }
            let cLo = blockOut.0 ^ iv2Lo
            let cHi = blockOut.1 ^ iv2Hi
            _ = withUnsafePointer(to: cLo) { memcpy(output.advanced(by: offset), $0, 8) }
            _ = withUnsafePointer(to: cHi) { memcpy(output.advanced(by: offset + 8), $0, 8) }
            iv1Lo = cLo
            iv1Hi = cHi
            iv2Lo = pLo
            iv2Hi = pHi
        }
    } else {
        for idx in 0..<blocks {
            let offset = idx * 16
            var cLo: UInt64 = 0
            var cHi: UInt64 = 0
            memcpy(&cLo, input.advanced(by: offset), 8)
            memcpy(&cHi, input.advanced(by: offset + 8), 8)
            blockIn.0 = cLo ^ iv2Lo
            blockIn.1 = cHi ^ iv2Hi
            let rc = withUnsafePointer(to: &blockIn) { inPtr in
                withUnsafeMutablePointer(to: &blockOut) { outPtr in
                    CCCryptorUpdate(ref, inPtr, 16, outPtr, 16, &moved)
                }
            }
            if rc != kCCSuccess { return -3 }
            let pLo = blockOut.0 ^ iv1Lo
            let pHi = blockOut.1 ^ iv1Hi
            _ = withUnsafePointer(to: pLo) { memcpy(output.advanced(by: offset), $0, 8) }
            _ = withUnsafePointer(to: pHi) { memcpy(output.advanced(by: offset + 8), $0, 8) }
            iv1Lo = cLo
            iv1Hi = cHi
            iv2Lo = pLo
            iv2Hi = pHi
        }
    }
    return 0
}
