import collections
import wx


class LiveChartPanel(wx.Panel):
    """Panel de gráficos en tiempo real para CPU y RAM sin dependencias externas."""

    def __init__(self, parent, max_points: int = 60):
        super().__init__(parent)
        self.max_points = max_points
        self.cpu_history = collections.deque([0.0] * max_points, maxlen=max_points)
        self.ram_history = collections.deque([0.0] * max_points, maxlen=max_points)
        self.dark_mode = False

        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, lambda e: self.Refresh())

    def add_sample(self, cpu_pct: float, ram_pct: float):
        self.cpu_history.append(max(0.0, min(100.0, cpu_pct)))
        self.ram_history.append(max(0.0, min(100.0, ram_pct)))
        self.Refresh()

    def set_dark_mode(self, enabled: bool):
        self.dark_mode = enabled
        self.Refresh()

    def on_paint(self, event):
        dc = wx.AutoBufferedPaintDC(self)
        gc = wx.GraphicsContext.Create(dc)
        if not gc:
            return

        w, h = self.GetClientSize()
        bg_color = wx.Colour(30, 32, 36) if self.dark_mode else wx.Colour(250, 251, 253)
        grid_color = wx.Colour(55, 58, 64) if self.dark_mode else wx.Colour(225, 228, 232)
        text_color = wx.Colour(220, 223, 228) if self.dark_mode else wx.Colour(50, 55, 60)

        dc.SetBackground(wx.Brush(bg_color))
        dc.Clear()

        pad_left, pad_right, pad_top, pad_bottom = 42, 16, 28, 20
        plot_w = max(10, w - pad_left - pad_right)
        plot_h = max(10, h - pad_top - pad_bottom)

        # Cuadrícula horizontal (0%, 25%, 50%, 75%, 100%)
        gc.SetPen(wx.Pen(grid_color, 1, wx.PENSTYLE_DOT))
        font = wx.Font(8, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL)
        gc.SetFont(font, text_color)

        for pct in (0, 25, 50, 75, 100):
            y = pad_top + plot_h * (1.0 - pct / 100.0)
            gc.StrokeLine(pad_left, y, pad_left + plot_w, y)
            gc.DrawText(f"{pct}%", 6, y - 6)

        # Leyenda superior
        cpu_now = self.cpu_history[-1] if self.cpu_history else 0.0
        ram_now = self.ram_history[-1] if self.ram_history else 0.0
        gc.SetFont(wx.Font(9, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD), wx.Colour(52, 152, 219))
        gc.DrawText(f"● CPU: {cpu_now:.1f}%", pad_left, 6)
        gc.SetFont(wx.Font(9, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD), wx.Colour(46, 204, 113))
        gc.DrawText(f"● RAM: {ram_now:.1f}%", pad_left + 110, 6)

        self._draw_series(gc, self.cpu_history, wx.Colour(52, 152, 219), pad_left, pad_top, plot_w, plot_h)
        self._draw_series(gc, self.ram_history, wx.Colour(46, 204, 113), pad_left, pad_top, plot_w, plot_h)

    def _draw_series(self, gc, data, color, x0, y0, w, h):
        if len(data) < 2:
            return
        path = gc.CreatePath()
        step_x = w / (self.max_points - 1)
        for i, val in enumerate(data):
            x = x0 + i * step_x
            y = y0 + h * (1.0 - val / 100.0)
            if i == 0:
                path.MoveToPoint(x, y)
            else:
                path.AddLineToPoint(x, y)
        gc.SetPen(wx.Pen(color, 2))
        gc.StrokePath(path)
