-- Latar kartu membulat (rounded) ala Catppuccin Macchiato
require("cairo")
require("cairo_xlib")

function conky_draw_bg()
    if conky_window == nil then return end
    local w, h = conky_window.width, conky_window.height
    if w <= 1 or h <= 1 then return end

    local cs = cairo_xlib_surface_create(conky_window.display, conky_window.drawable, conky_window.visual, w, h)
    local cr = cairo_create(cs)

    local x, y, r = 1.5, 1.5, 18
    local cw, ch = w - 3, h - 3

    cairo_new_sub_path(cr)
    cairo_arc(cr, x + cw - r, y + r, r, -math.pi / 2, 0)
    cairo_arc(cr, x + cw - r, y + ch - r, r, 0, math.pi / 2)
    cairo_arc(cr, x + r, y + ch - r, r, math.pi / 2, math.pi)
    cairo_arc(cr, x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cairo_close_path(cr)

    -- Base #24273a, sedikit transparan
    cairo_set_source_rgba(cr, 0x24 / 255, 0x27 / 255, 0x3a / 255, 0.90)
    cairo_fill_preserve(cr)

    -- Border tipis Surface1 #494d64
    cairo_set_source_rgba(cr, 0x49 / 255, 0x4d / 255, 0x64 / 255, 0.85)
    cairo_set_line_width(cr, 1.25)
    cairo_stroke(cr)

    cairo_destroy(cr)
    cairo_surface_destroy(cs)
end
