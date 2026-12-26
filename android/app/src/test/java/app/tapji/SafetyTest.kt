package app.tapji

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The same examples as test_server.py, because the phone is where these have to hold. */
class SafetyTest {
    private fun hides(text: String, left: String) = assertEquals(left, ScreenReader.hideCodes(text))

    @Test fun `codes are hidden however they are written`() {
        hides("Your OTP is 482913", "Your OTP is ####")
        hides("Your OTP is 482 913.", "Your OTP is ####.")
        hides("482-913 is your code", "#### is your code")
        hides("4 8 2 9 1 3", "####")
        hides("कोड ४८२ ९१३", "कोड ####")
    }

    @Test fun `card, Aadhaar and phone numbers never come back`() {
        hides("4111111111111111", "####")
        hides("4111 1111 1111 1111", "#### #### #### ####")
        hides("123456789012", "####")
        hides("98765 43210", "#### ####")
        assertFalse(ScreenReader.hideCodes("+91 98765 43210").contains("98765"))
    }

    @Test fun `ordinary numbers stay`() {
        for (text in listOf("48% used - 8.33 GB free", "00h 05m 00s", "Sat, Dec 26", "10:11 PM", "Rs 49", "9123456780", "+919123456780")) hides(text, text)
    }

    @Test fun `bank and payment apps are off limits`() {
        for (app in listOf("com.phonepe.app", "com.Version1", "com.example.mybank")) assertTrue(ScreenReader.isBlocked(app))
        assertFalse(ScreenReader.isBlocked("com.example.newpay"))
        ScreenReader.payment = setOf("com.example.newpay")
        assertTrue(ScreenReader.isBlocked("com.example.newpay"))
        ScreenReader.payment = emptySet()
        assertFalse(ScreenReader.isBlocked("com.whatsapp"))
    }
}
