package io.github.long173.onmyojitool

import java.util.Locale

/**
 * The app's language: Vietnamese on a phone set to Vietnamese, English on any
 * other. There is no setting for it; the phone's own language is the choice.
 *
 * The Python side gets the same answer through [code], so the panel's task
 * texts and the words drawn here never disagree. Each text is written as its
 * Vietnamese and English pair at the place it is shown, the way the PC app
 * keeps its Vietnamese in the code beside a table of English.
 */
object Lang {
    val english: Boolean = Locale.getDefault().language != "vi"

    val code: String get() = if (english) "en" else "vi"

    fun t(vietnamese: String, english: String) = if (this.english) english else vietnamese
}
