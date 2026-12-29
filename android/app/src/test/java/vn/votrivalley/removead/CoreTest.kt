package vn.votrivalley.removead

import org.junit.Assert.assertEquals
import org.junit.Test

class CoreTest {
    private fun page(volume: String, name: String, hash: String, width: Int = 1200, height: Int = 1600) =
        Picture(name, volume, volume, "$volume/$name", "jpg", width, height, hash)

    @Test fun picksOnlyRepeatedOddImages() {
        val pages = (1..4).flatMap { v ->
            listOf(page("t$v", "1.jpg", "page$v-1"), page("t$v", "2.jpg", "page$v-2"), page("t$v", "3.jpg", "intro"),
                page("t$v", "4.jpg", "ad", 800, 600))
        }
        val groups = findAds(pages, 3, false)
        assertEquals(listOf("ad" to true, "intro" to false), groups.map { it.items[0].hash to it.picked })
        assertEquals(4, groups[0].volumes)
    }

    @Test fun tooFewVolumesFindsNothing() {
        val pages = listOf(page("t1", "1.jpg", "ad", 800, 600), page("t1", "2.jpg", "a"), page("t1", "3.jpg", "b"))
        assertEquals(0, findAds(pages, 3, false).size)
    }
}
