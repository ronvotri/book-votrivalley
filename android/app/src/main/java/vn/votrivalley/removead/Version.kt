package vn.votrivalley.removead

/** "v1.10" mới hơn "1.9": so từng số. */
fun isNewer(tag: String, current: String): Boolean {
    val a = Regex("\\d+").findAll(tag).map { it.value.toInt() }.toList()
    val b = Regex("\\d+").findAll(current).map { it.value.toInt() }.toList()
    for (i in 0 until maxOf(a.size, b.size)) {
        val diff = a.getOrElse(i) { 0 } - b.getOrElse(i) { 0 }
        if (diff != 0) return diff > 0
    }
    return false
}
