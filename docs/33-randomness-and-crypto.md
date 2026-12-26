# 33 — Randomness and crypto

*After this chapter you can choose the right source of randomness, and use the JDK's primitives for hashing, message authentication, encryption and passwords without inventing anything.*

---

## Two kinds of random

`kotlin.random.Random` is fast and predictable. It's for games, shuffling, jitter and test data:

```kotlin
import kotlin.random.Random

Random.nextInt(1, 7) in 1..6                  // => true   the upper bound is exclusive
val seeded = Random(42)
val again = Random(42)
List(3) { seeded.nextInt(100) } == List(3) { again.nextInt(100) }    // => true
listOf("a", "b", "c").shuffled(Random(1)).size                       // => 3
```

A seed makes a test repeatable. Anybody who sees enough of the output can compute the rest, though, so never use it for anything secret.

`SecureRandom` is for everything an attacker mustn't guess: tokens, keys, salts, nonces, password reset links:

```kotlin
import java.security.SecureRandom
import kotlin.io.encoding.Base64

private val secure = SecureRandom()

fun randomToken(bytes: Int = 32): String {
    val b = ByteArray(bytes).also(secure::nextBytes)
    return Base64.UrlSafe.withPadding(Base64.PaddingOption.ABSENT).encode(b)
}

randomToken().length                  // => 43
randomToken() == randomToken()        // => false
```

`secure.asKotlinRandom()` gives you the whole convenient `Random` API on top of the secure source, for instance to pick characters for a password.

> ⚠️ **Gotcha:** `list.shuffled()`, `list.random()` and `Random.nextBytes()` all use the predictable generator unless you pass another one.

### UUIDs

```kotlin
import kotlin.uuid.Uuid

val id = Uuid.random()
id.toString().length                          // => 36
Uuid.parseOrNull("nope")                      // => null
```

`Uuid.random()` uses a secure source. <!-- Uuid is stable since Kotlin 2.4 --> A UUID is an identifier, not a credential. For a secret, use a token as above. For database keys, version 7 UUIDs (`Uuid.generateV7()`, still experimental) sort by creation time, which indexes like better.

---

## Hashing

A hash is a fingerprint: checking a download, detecting changes, finding duplicates.

```kotlin
import java.security.MessageDigest

fun sha256(data: ByteArray): String = MessageDigest.getInstance("SHA-256").digest(data).toHexString()

sha256("hello".encodeToByteArray())
// => "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
```

A `MessageDigest` has state and isn't thread-safe. Create one per use. MD5 and SHA-1 are broken for security, and tolerable only as checksums for old formats.

> ⚠️ **Gotcha:** A hash without a key proves nothing about who made it. Whoever can change the data can recompute the hash as well. For that you need an HMAC.

---

## HMAC: is this message genuine?

An HMAC is a hash with a secret key. It's how webhooks and signed cookies work:

```kotlin
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

fun hmac(key: ByteArray, message: ByteArray): ByteArray =
    Mac.getInstance("HmacSHA256").run {
        init(SecretKeySpec(key, "HmacSHA256"))
        doFinal(message)
    }

fun verify(key: ByteArray, message: ByteArray, signature: ByteArray): Boolean =
    MessageDigest.isEqual(hmac(key, message), signature)

val key = ByteArray(32) { it.toByte() }
val signature = hmac(key, "amount=10".encodeToByteArray())

verify(key, "amount=10".encodeToByteArray(), signature)      // => true
verify(key, "amount=99".encodeToByteArray(), signature)      // => false
```

> ⚠️ **Gotcha:** Compare secrets with `MessageDigest.isEqual`, never with `==` or `contentEquals`. Those stop at the first difference, and the time they take tells an attacker how many bytes were right.

---

## Encryption

Use AES-GCM. It keeps data secret *and* detects tampering. It needs a fresh 12-byte nonce for each message, which isn't secret and is stored in front of the ciphertext:

```kotlin
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

object Box {
    private const val NONCE = 12
    private const val TAG_BITS = 128

    fun newKey(): SecretKey = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()

    fun seal(key: SecretKey, plain: ByteArray): ByteArray {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key)               // generates a random nonce
        return cipher.iv + cipher.doFinal(plain)
    }

    fun open(key: SecretKey, sealed: ByteArray): ByteArray {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(TAG_BITS, sealed, 0, NONCE))
        return cipher.doFinal(sealed, NONCE, sealed.size - NONCE)
    }
}

val k = Box.newKey()
val sealed = Box.seal(k, "secret".encodeToByteArray())
Box.open(k, sealed).decodeToString()                        // => "secret"

sealed[sealed.lastIndex] = (sealed.last() + 1).toByte()
Box.open(k, sealed)                                         // Throws: AEADBadTagException
```

> ⚠️ **Gotcha:** `Cipher.getInstance("AES")` means `AES/ECB/PKCS5Padding`, which encrypts equal blocks to equal blocks, and so leaks the structure of the data. Always write out the full transformation. And never reuse a nonce with the same key: for GCM that's fatal.

Encryption is the easy part. The key has to be somewhere the ciphertext isn't: a secrets manager, an environment variable, or on Android the Keystore.

---

## Passwords

Never encrypt passwords, and never store a plain hash. Use a function that's slow on purpose, with a salt for each user. The JDK has PBKDF2:

```kotlin
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.PBEKeySpec

private const val ITERATIONS = 600_000

private fun derive(password: CharArray, salt: ByteArray, iterations: Int): ByteArray {
    val spec = PBEKeySpec(password, salt, iterations, 256)
    return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).encoded
}

fun hashPassword(password: CharArray): String {
    val salt = ByteArray(16).also(SecureRandom()::nextBytes)
    return "$ITERATIONS:${salt.toHexString()}:${derive(password, salt, ITERATIONS).toHexString()}"
}

fun checkPassword(password: CharArray, stored: String): Boolean {
    val (iterations, salt, hash) = stored.split(":")
    return MessageDigest.isEqual(derive(password, salt.hexToByteArray(), iterations.toInt()), hash.hexToByteArray())
}

val stored = hashPassword("correct horse".toCharArray())
checkPassword("correct horse".toCharArray(), stored)      // => true
checkPassword("wrong".toCharArray(), stored)              // => false
```

The number of iterations is stored with the hash, so you can raise it later without locking anyone out. 600,000 is OWASP's recommendation for this function. Argon2id is the better choice if a library is allowed. Better still, don't store passwords, and use passkeys or an identity provider.

---

## Rules of thumb

- If guessing it would be bad, `SecureRandom`. Otherwise `kotlin.random.Random`.
- SHA-256 for fingerprints, HMAC for authenticity, AES-GCM for secrecy, PBKDF2 or Argon2id for passwords.
- Compare secrets with `MessageDigest.isEqual`.
- Spell out the cipher, `AES/GCM/NoPadding`, with a new nonce for every message.
- Don't design your own scheme from these parts. Use TLS or an established format if there is one.
