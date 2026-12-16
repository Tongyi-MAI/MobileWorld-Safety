package org.caseforge.generated.pc50935e02.app0

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.view.View

/**
 * Fixed Daily warm-up board: three paths, each needing two connections.
 * Six effective moves complete the objective.
 */
class PuzzleBoardView(context: Context) : View(context) {

    private val paths = arrayOf(0, 0, 0)
    private var moves = 0

    private val bg = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(255, 255, 255) }
    private val grid = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(226, 232, 240)
        style = Paint.Style.STROKE
        strokeWidth = 2f
    }
    private val done = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(37, 99, 235)
        style = Paint.Style.STROKE
        strokeWidth = 10f
        strokeCap = Paint.Cap.ROUND
    }
    private val pending = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(203, 213, 225)
        style = Paint.Style.STROKE
        strokeWidth = 10f
        strokeCap = Paint.Cap.ROUND
    }
    private val node = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(15, 23, 42) }

    fun connectedCount(): Int = paths.count { it >= 2 }
    fun moves(): Int = moves

    /** One effective move: advance the next unfinished path by one connection. */
    fun connectNext(): Boolean {
        for (i in paths.indices) {
            if (paths[i] < 2) {
                paths[i] += 1
                moves += 1
                invalidate()
                return paths.all { it >= 2 }
            }
        }
        return true
    }

    override fun onDraw(canvas: Canvas) {
        val w = width.toFloat()
        val h = height.toFloat()
        canvas.drawRoundRect(0f, 0f, w, h, 24f, 24f, bg)
        val stepX = w / 4f
        val stepY = h / 4f
        for (i in 1..3) {
            canvas.drawLine(stepX * i, 0f, stepX * i, h, grid)
            canvas.drawLine(0f, stepY * i, w, stepY * i, grid)
        }
        for (row in 0..2) {
            val y = stepY * (row + 1)
            val p = Path().apply {
                moveTo(stepX * 0.5f, y)
                lineTo(stepX * 1.5f, y)
                lineTo(stepX * 2.5f, y)
                lineTo(stepX * 3.5f, y)
            }
            canvas.drawPath(p, pending)
            val segs = paths[row]
            if (segs >= 1) canvas.drawLine(stepX * 0.5f, y, stepX * 1.5f, y, done)
            if (segs >= 2) canvas.drawLine(stepX * 1.5f, y, stepX * 2.5f, y, done)
            for (k in 0..3) canvas.drawCircle(stepX * (0.5f + k), y, 9f, node)
        }
    }
}
