package vn.votrivalley.downpic

import org.junit.Assert.assertEquals
import org.junit.Test

class CoreTest {
    @Test fun foldersComeFromTheAddress() {
        assertEquals("ninja/tap-65", folderFor("https://example.com/manga/ninja/tap-65/?r=1"))
        assertEquals("example.com", folderFor("https://example.com/"))
        assertEquals("a_b", folderFor("https://example.com/a%3Ab"))
    }
}
