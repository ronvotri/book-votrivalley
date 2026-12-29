package vn.votrivalley.removead

/** Một ảnh trong truyện. volume = thư mục chứa nó. */
data class Picture(val id: String, val parent: String, val volume: String, val path: String, val ext: String,
                   val width: Int, val height: Int, val hash: String)

data class Group(val items: List<Picture>, val volumes: Int, var picked: Boolean)

private fun <T> most(list: List<T>): T? = list.groupingBy { it }.eachCount().maxByOrNull { it.value }?.key

/** Cùng cách nhận quảng cáo với bản Windows: ảnh giống hệt nhau ở nhiều tập, khác khổ trang truyện thì tick sẵn. */
fun findAds(pages: List<Picture>, minVolumes: Int, listOdd: Boolean): List<Group> {
    val standard = most(pages.filter { it.width > 0 }.map { it.width to it.height }) ?: return emptyList()
    val standardExt = most(pages.map { it.ext })
    val ratio = standard.first.toDouble() / standard.second
    fun odd(p: Picture) = p.width > 0 &&
        (p.width.toDouble() / p.height).let { it < ratio * 0.85 || it > ratio * 1.15 }
    val groups = mutableListOf<Group>()
    for (items in pages.groupBy { it.hash }.values) {
        val volumes = items.map { it.volume }.distinct().size
        val first = items[0]
        if (volumes >= maxOf(2, minVolumes)) {
            val picked = (first.width > 0 && (first.width to first.height) != standard) ||
                first.ext != standardExt || odd(first)
            groups.add(Group(items, volumes, picked))
        } else if (listOdd && (odd(first) || first.ext != standardExt)) {
            groups.add(Group(items, volumes, false))
        }
    }
    return groups.sortedWith(compareBy<Group> { !it.picked }.thenByDescending { it.items.size })
}
