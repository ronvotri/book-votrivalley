package vn.votrivalley.reader

import org.junit.Assert.assertTrue
import org.junit.Test

class CoreTest {
    @Test fun comparesVersions() = assertTrue(isNewer("reader-v1.10", "1.9"))
}
