import json
import psutil
import wx
from charts import LiveChartPanel
from system_info import CATEGORIES


class AidaWxFrame(wx.Frame):
    def __init__(self):
        super().__init__(None, title="PyAIDA64 - Monitor e Información del Sistema", size=(1020, 680))
        self.current_category = "Resumen del Sistema"
        self.auto_refresh = True
        self.dark_mode = False
        self.all_rows: list[tuple[str, str]] = []

        self._init_menu()
        self._init_ui()
        self._init_timer()

        self.Centre()
        self.load_category(self.current_category)

    def _init_menu(self):
        menubar = wx.MenuBar()

        file_menu = wx.Menu()
        export_txt = file_menu.Append(wx.ID_SAVEAS, "&Exportar reporte (TXT)...\tCtrl+S")
        export_json = file_menu.Append(wx.ID_ANY, "Exportar reporte (&JSON)...")
        file_menu.AppendSeparator()
        exit_item = file_menu.Append(wx.ID_EXIT, "&Salir\tCtrl+Q")
        menubar.Append(file_menu, "&Archivo")

        view_menu = wx.Menu()
        refresh_item = view_menu.Append(wx.ID_REFRESH, "&Actualizar ahora\tF5")
        self.auto_refresh_item = view_menu.AppendCheckItem(wx.ID_ANY, "Actualización &automática (2s)")
        self.auto_refresh_item.Check(True)
        view_menu.AppendSeparator()
        self.dark_mode_item = view_menu.AppendCheckItem(wx.ID_ANY, "Tema &oscuro (Dark Mode)")
        menubar.Append(view_menu, "&Ver")

        help_menu = wx.Menu()
        about_item = help_menu.Append(wx.ID_ABOUT, "&Acerca de...")
        menubar.Append(help_menu, "A&yuda")

        self.SetMenuBar(menubar)

        self.Bind(wx.EVT_MENU, self.on_export_txt, export_txt)
        self.Bind(wx.EVT_MENU, self.on_export_json, export_json)
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), exit_item)
        self.Bind(wx.EVT_MENU, lambda e: self.load_category(self.current_category), refresh_item)
        self.Bind(wx.EVT_MENU, self.on_toggle_auto_refresh, self.auto_refresh_item)
        self.Bind(wx.EVT_MENU, self.on_toggle_dark_mode, self.dark_mode_item)
        self.Bind(wx.EVT_MENU, self.on_about, about_item)

    def _init_ui(self):
        self.CreateStatusBar()
        self.SetStatusText("Listo")

        self.splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE | wx.SP_3D)

        # Panel izquierdo: Árbol de categorías
        self.tree = wx.TreeCtrl(self.splitter, style=wx.TR_DEFAULT_STYLE | wx.TR_HIDE_ROOT)
        root = self.tree.AddRoot("Sistema")
        self.tree_items = {}
        for cat in CATEGORIES:
            item = self.tree.AppendItem(root, cat)
            self.tree_items[cat] = item

        self.tree.Bind(wx.EVT_TREE_SEL_CHANGED, self.on_tree_select)

        # Panel derecho: Buscador + Lista + Gráfico en vivo
        self.right_panel = wx.Panel(self.splitter)
        right_sizer = wx.BoxSizer(wx.VERTICAL)

        self.search_ctrl = wx.SearchCtrl(self.right_panel, style=wx.TE_PROCESS_ENTER)
        self.search_ctrl.SetDescriptiveText("Buscar propiedad o valor...")
        self.search_ctrl.ShowCancelButton(True)
        self.search_ctrl.Bind(wx.EVT_TEXT, self.on_search)
        self.search_ctrl.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, self.on_search_clear)
        right_sizer.Add(self.search_ctrl, 0, wx.EXPAND | wx.ALL, 6)

        self.list_ctrl = wx.ListCtrl(self.right_panel, style=wx.LC_REPORT | wx.LC_HRULES | wx.LC_VRULES)
        self.list_ctrl.InsertColumn(0, "Propiedad", width=290)
        self.list_ctrl.InsertColumn(1, "Valor", width=460)
        self.list_ctrl.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK, self.on_list_right_click)
        self.list_ctrl.Bind(wx.EVT_KEY_DOWN, self.on_list_key_down)
        right_sizer.Add(self.list_ctrl, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        self.chart_panel = LiveChartPanel(self.right_panel)
        self.chart_panel.SetMinSize((-1, 180))
        right_sizer.Add(self.chart_panel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        self.chart_panel.Hide()

        self.right_panel.SetSizer(right_sizer)
        self.splitter.SplitVertically(self.tree, self.right_panel, 240)
        self.splitter.SetMinimumPaneSize(170)

        self.tree.SelectItem(self.tree_items[self.current_category])

    def _init_timer(self):
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_timer, self.timer)
        self.timer.Start(2000)

    def on_timer(self, event):
        if not self.auto_refresh:
            return
        cpu = psutil.cpu_percent(interval=None)
        ram = psutil.virtual_memory().percent
        self.chart_panel.add_sample(cpu, ram)

        if self.current_category in ("Rendimiento en Vivo", "CPU (Procesador)", "Memoria (RAM)", "Procesos Activos"):
            self.load_category(self.current_category)

    def on_toggle_auto_refresh(self, event):
        self.auto_refresh = self.auto_refresh_item.IsChecked()
        self.SetStatusText(f"Actualización automática: {'Activada' if self.auto_refresh else 'Desactivada'}")

    def on_toggle_dark_mode(self, event):
        self.dark_mode = self.dark_mode_item.IsChecked()
        self._apply_theme()

    def _apply_theme(self):
        if self.dark_mode:
            bg = wx.Colour(30, 32, 36)
            panel_bg = wx.Colour(37, 40, 46)
            fg = wx.Colour(225, 228, 232)
        else:
            bg = wx.NullColour
            panel_bg = wx.NullColour
            fg = wx.NullColour

        for ctrl in (self, self.right_panel, self.tree, self.list_ctrl, self.search_ctrl):
            ctrl.SetBackgroundColour(panel_bg if ctrl != self else bg)
            ctrl.SetForegroundColour(fg)
            ctrl.Refresh()

        self.chart_panel.set_dark_mode(self.dark_mode)
        self._render_rows()

    def on_tree_select(self, event):
        item = event.GetItem()
        if item.IsOk():
            cat = self.tree.GetItemText(item)
            if cat in CATEGORIES:
                self.current_category = cat
                self.chart_panel.Show(cat == "Rendimiento en Vivo")
                self.right_panel.Layout()
                self.load_category(cat)

    def load_category(self, category: str):
        getter = CATEGORIES.get(category)
        if not getter:
            return
        self.all_rows = getter()
        self._render_rows()

    def _render_rows(self):
        query = self.search_ctrl.GetValue().strip().lower()
        rows = [
            (p, v) for p, v in self.all_rows
            if not query or query in str(p).lower() or query in str(v).lower()
        ]

        alt_bg = wx.Colour(45, 49, 56) if self.dark_mode else wx.Colour(245, 247, 250)
        normal_bg = wx.Colour(37, 40, 46) if self.dark_mode else wx.NullColour
        fg = wx.Colour(225, 228, 232) if self.dark_mode else wx.NullColour

        self.list_ctrl.Freeze()
        self.list_ctrl.DeleteAllItems()
        for idx, (prop, val) in enumerate(rows):
            self.list_ctrl.InsertItem(idx, str(prop))
            self.list_ctrl.SetItem(idx, 1, str(val))
            self.list_ctrl.SetItemBackgroundColour(idx, alt_bg if idx % 2 == 1 else normal_bg)
            if self.dark_mode:
                self.list_ctrl.SetItemTextColour(idx, fg)
        self.list_ctrl.Thaw()
        self.SetStatusText(f"Categoría: {self.current_category} ({len(rows)} elementos)")

    def on_search(self, event):
        self._render_rows()

    def on_search_clear(self, event):
        self.search_ctrl.SetValue("")
        self._render_rows()

    def _copy_selected_row(self, value_only: bool = False):
        idx = self.list_ctrl.GetFirstSelected()
        if idx == -1:
            return
        prop = self.list_ctrl.GetItemText(idx, 0)
        val = self.list_ctrl.GetItemText(idx, 1)
        text = val if value_only else f"{prop}: {val}"
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(text))
            wx.TheClipboard.Close()
            self.SetStatusText(f"Copiado al portapapeles: {text}")

    def on_list_right_click(self, event):
        menu = wx.Menu()
        copy_both = menu.Append(wx.ID_COPY, "Copiar Propiedad y Valor\tCtrl+C")
        copy_val = menu.Append(wx.ID_ANY, "Copiar solo Valor")
        self.Bind(wx.EVT_MENU, lambda e: self._copy_selected_row(False), copy_both)
        self.Bind(wx.EVT_MENU, lambda e: self._copy_selected_row(True), copy_val)
        self.PopupMenu(menu)
        menu.Destroy()

    def on_list_key_down(self, event):
        if event.ControlDown() and event.GetKeyCode() == ord("C"):
            self._copy_selected_row(False)
        else:
            event.Skip()

    def on_export_txt(self, event):
        with wx.FileDialog(
            self,
            "Guardar reporte TXT",
            wildcard="Archivos de texto (*.txt)|*.txt",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
        ) as dlg:
            if dlg.ShowModal() == wx.ID_CANCEL:
                return
            path = dlg.GetPath()
            with open(path, "w", encoding="utf-8") as f:
                for cat, getter in CATEGORIES.items():
                    f.write(f"=== {cat} ===\n")
                    for prop, val in getter():
                        f.write(f"{prop}: {val}\n")
                    f.write("\n")
            wx.MessageBox("Reporte TXT exportado correctamente.", "Éxito", wx.OK | wx.ICON_INFORMATION)

    def on_export_json(self, event):
        with wx.FileDialog(
            self,
            "Guardar reporte JSON",
            wildcard="Archivos JSON (*.json)|*.json",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
        ) as dlg:
            if dlg.ShowModal() == wx.ID_CANCEL:
                return
            path = dlg.GetPath()
            data = {cat: dict(getter()) for cat, getter in CATEGORIES.items()}
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            wx.MessageBox("Reporte JSON exportado correctamente.", "Éxito", wx.OK | wx.ICON_INFORMATION)

    def on_about(self, event):
        info = wx.adv.AboutDialogInfo() if hasattr(wx, "adv") else None
        if info:
            info.SetName("PyAIDA64")
            info.SetVersion("1.1")
            info.SetDescription("Herramienta de diagnóstico, gráficos en vivo y monitoreo del sistema en wxPython.")
            wx.adv.AboutBox(info)
        else:
            wx.MessageBox(
                "PyAIDA64 v1.1\nHerramienta de diagnóstico del sistema en wxPython.",
                "Acerca de",
                wx.OK | wx.ICON_INFORMATION,
            )


if __name__ == "__main__":
    app = wx.App(False)
    frame = AidaWxFrame()
    frame.Show()
    app.MainLoop()
