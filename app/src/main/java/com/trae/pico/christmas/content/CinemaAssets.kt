package com.trae.pico.christmas.content

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import kotlin.math.*

internal const val CINE_RATE = 22050
private const val CINE_TAU = 6.2831853f

internal val blessings = listOf(
    "平安喜乐" to "愿你岁岁平安·日日喜乐",
    "好运连连" to "星光落满肩头·好运接踵而至",
    "万事胜意" to "所愿皆所得·所行皆坦途",
    "心想事成" to "许下的愿望·都会被星鲸听见",
    "岁岁无忧" to "一岁一礼·一寸欢喜",
    "暖冬安好" to "雪落屋檐·灯火可亲",
    "福星高照" to "今夜星河·为你而亮",
    "喜乐长安" to "愿所念皆近·所遇皆暖"
)

private fun smooth(x: Float): Float {
    val t = x.coerceIn(0f, 1f)
    return t * t * (3 - 2 * t)
}

/** Velvet-and-gold keepsake card, drawn once per pop. */
internal fun blessingCard(idx: Int, serial: Int): Bitmap {
    val w = 768
    val h = 1088
    val wf = w.toFloat()
    val hf = h.toFloat()
    val b = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
    val c = Canvas(b)
    val p = Paint(Paint.ANTI_ALIAS_FLAG)
    p.shader = android.graphics.LinearGradient(0f, 0f, 0f, hf, 0xff4a0d1c.toInt(), 0xff14060d.toInt(), android.graphics.Shader.TileMode.CLAMP)
    c.drawRect(0f, 0f, wf, hf, p)
    p.shader = null
    p.style = Paint.Style.STROKE
    p.strokeWidth = 1.4f
    p.color = 0x22ffd27a
    var x = -h
    while (x < w + h) {
        c.drawLine(x.toFloat(), 0f, (x + h).toFloat(), hf, p)
        c.drawLine((x + h).toFloat(), 0f, x.toFloat(), hf, p)
        x += 64
    }
    p.style = Paint.Style.FILL
    p.shader = android.graphics.RadialGradient(wf / 2, hf * .42f, wf * .66f, 0x66ffb45a, 0x00ffb45a, android.graphics.Shader.TileMode.CLAMP)
    c.drawRect(0f, 0f, wf, hf, p)
    val rnd = kotlin.random.Random(idx * 31 + serial)
    p.shader = null
    repeat(46) {
        p.color = android.graphics.Color.argb(60 + rnd.nextInt(150), 255, 250, 235)
        c.drawCircle(rnd.nextFloat() * wf, rnd.nextFloat() * hf, 1.5f + rnd.nextFloat() * 3.5f, p)
    }
    val gold = android.graphics.LinearGradient(
        0f, 0f, wf, hf,
        intArrayOf(0xfff7dc8a.toInt(), 0xffb97a24.toInt(), 0xfff2cf72.toInt()), null,
        android.graphics.Shader.TileMode.CLAMP
    )
    p.shader = gold
    p.style = Paint.Style.STROKE
    p.strokeWidth = 9f
    c.drawRoundRect(18f, 18f, wf - 18f, hf - 18f, 38f, 38f, p)
    p.strokeWidth = 2.5f
    c.drawRoundRect(42f, 42f, wf - 42f, hf - 42f, 26f, 26f, p)
    p.style = Paint.Style.FILL
    for ((cx, cy) in listOf(58f to 58f, wf - 58f to 58f, 58f to hf - 58f, wf - 58f to hf - 58f)) {
        c.save()
        c.rotate(45f, cx, cy)
        c.drawRect(cx - 9f, cy - 9f, cx + 9f, cy + 9f, p)
        c.restore()
    }
    fun star(cx: Float, cy: Float, r: Float) {
        val path = android.graphics.Path()
        for (k in 0..7) {
            val rr = if (k % 2 == 0) r else r * .28f
            val a = k * .7853982f - 1.5707964f
            val px = cx + rr * cos(a)
            val py = cy + rr * sin(a)
            if (k == 0) path.moveTo(px, py) else path.lineTo(px, py)
        }
        path.close()
        c.drawPath(path, p)
    }
    star(wf / 2, 210f, 26f)
    star(wf / 2 - 78f, 214f, 15f)
    star(wf / 2 + 78f, 214f, 15f)
    p.shader = null
    p.color = 0xfff6d98c.toInt()
    p.textAlign = Paint.Align.CENTER
    p.typeface = android.graphics.Typeface.create(android.graphics.Typeface.SERIF, android.graphics.Typeface.BOLD)
    p.textSize = 46f
    p.letterSpacing = .3f
    c.drawText("2026   圣诞祝福", wf / 2, 150f, p)
    val title = blessings[idx].first
    val sub = blessings[idx].second.split("·")
    p.letterSpacing = .08f
    p.textSize = 230f
    p.shader = android.graphics.LinearGradient(
        0f, 300f, 0f, 770f,
        intArrayOf(0xfffff2b8.toInt(), 0xffe9b04a.toInt(), 0xffb87220.toInt()), null,
        android.graphics.Shader.TileMode.CLAMP
    )
    p.setShadowLayer(18f, 0f, 7f, 0xaa000000.toInt())
    c.drawText(title.substring(0, 2), wf / 2, 510f, p)
    c.drawText(title.substring(2), wf / 2, 745f, p)
    p.clearShadowLayer()
    p.shader = gold
    p.style = Paint.Style.STROKE
    p.strokeWidth = 2.5f
    c.drawLine(150f, 812f, wf / 2 - 22f, 812f, p)
    c.drawLine(wf / 2 + 22f, 812f, wf - 150f, 812f, p)
    p.style = Paint.Style.FILL
    c.save()
    c.rotate(45f, wf / 2, 812f)
    c.drawRect(wf / 2 - 9f, 803f, wf / 2 + 9f, 821f, p)
    c.restore()
    p.shader = null
    p.color = 0xfff8e3b8.toInt()
    p.letterSpacing = .12f
    p.textSize = 47f
    p.typeface = android.graphics.Typeface.create(android.graphics.Typeface.SERIF, android.graphics.Typeface.NORMAL)
    sub.forEachIndexed { k, line -> c.drawText(line, wf / 2, 885f + 58f * k, p) }
    p.color = 0xaaf0cf88.toInt()
    p.textSize = 30f
    p.letterSpacing = .2f
    c.drawText("鲸夜平安  ·  午夜玩具奇境", wf / 2, 1010f, p)
    p.textSize = 26f
    c.drawText("No. $serial", wf / 2, 1050f, p)
    return b
}

private fun pcm(v: Float) = (v * 32767f).toInt().coerceIn(-32767, 32767).toShort()

/** Crackling hearth: low-passed noise plus random pops. */
internal fun synthFire(): ShortArray {
    val n = (CINE_RATE * 2.6f).toInt()
    val r = kotlin.random.Random(11)
    var lp = 0f
    var pop = 0f
    return ShortArray(n) { i ->
        val s = i / CINE_RATE.toFloat()
        val noise = r.nextFloat() * 2f - 1f
        lp += (noise - lp) * .08f
        if (r.nextFloat() < .0016f) pop = 1f
        pop *= .992f
        pcm((lp * .55f + noise * pop * .9f) * min(1f, s * 8f) * (1f - smooth((s - 2f) / .6f)) * .5f)
    }
}

/** Music-box fragment of a carol, plucked sine pairs. */
internal fun synthBox(): ShortArray {
    val notes = floatArrayOf(392f, 440f, 392f, 330f, 392f, 440f, 392f, 330f, 587f, 587f, 494f, 523f, 523f, 392f, 440f, 440f, 523f, 494f, 440f, 392f, 440f, 392f, 330f)
    val step = .24f
    val total = notes.size * step + .8f
    val n = (CINE_RATE * total).toInt()
    return ShortArray(n) { i ->
        val s = i / CINE_RATE.toFloat()
        val k = min(notes.size - 1, (s / step).toInt())
        var v = 0f
        for (j in max(0, k - 2)..k) {
            val ts = s - j * step
            if (ts >= 0f) v += (sin(CINE_TAU * notes[j] * ts) + .35f * sin(CINE_TAU * 2f * notes[j] * ts)) * exp(-4.5f * ts)
        }
        pcm(v * .3f * (1f - smooth((s - (total - .4f)) / .4f)))
    }
}

/** Slow gliding whale call with a fifth above. */
internal fun synthWhale(): ShortArray {
    val dur = 3.2f
    val n = (CINE_RATE * dur).toInt()
    var ph = 0f
    var ph2 = 0f
    return ShortArray(n) { i ->
        val s = i / CINE_RATE.toFloat()
        val f = 240f + 110f * sin(s * 1.15f) + 40f * sin(s * 2.9f)
        ph += CINE_TAU * f / CINE_RATE
        ph2 += CINE_TAU * f * 1.5f / CINE_RATE
        val e = sin(3.14159f * s / dur)
        pcm((sin(ph) + .45f * sin(2f * ph) + .2f * sin(3.02f * ph) + .35f * sin(ph2)) * e * e * .2f)
    }
}
