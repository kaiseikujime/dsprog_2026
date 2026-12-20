import flet as ft
import requests

# 気象庁APIのURL
AREA_URL = "https://www.jma.go.jp/bosai/common/const/area.json"
FORECAST_URL = "https://www.jma.go.jp/bosai/forecast/data/forecast/{code}.json"

# 気象庁APIの仕様上、別コードのJSONを参照する必要がある地域の変換表
CODE_MAPPING = {
    "014030": "014100",  # 十勝地方 -> 釧路・根室・十勝地方
    "460040": "460100",  # 奄美地方 -> 鹿児島県
}


# 天気コード（先頭1文字）からアイコンと天気名を返す関数
def get_weather_info(code: str):
    if not code:
        return ft.Icons.HELP_OUTLINE, "不明", ft.Colors.GREY
    first = code[0]
    if first == "1":
        return ft.Icons.WB_SUNNY, "晴れ", ft.Colors.ORANGE
    elif first == "2":
        return ft.Icons.CLOUD, "くもり", ft.Colors.BLUE_GREY
    elif first == "3":
        return ft.Icons.UMBRELLA, "雨", ft.Colors.BLUE
    elif first == "4":
        return ft.Icons.AC_UNIT, "雪", ft.Colors.LIGHT_BLUE
    return ft.Icons.WB_CLOUDY, "その他", ft.Colors.GREY


def main(page: ft.Page):
    page.title = "天気予報アプリ"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0

    # 上部のタイトルバー
    page.appbar = ft.AppBar(
        title=ft.Text("天気予報", color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
        bgcolor=ft.Colors.DEEP_PURPLE_700,
        leading=ft.Icon(ft.Icons.WB_SUNNY, color=ft.Colors.WHITE),
    )

    # 右側：選択中の地域名と天気カードを表示するエリア
    selected_area_title = ft.Text(
        "左のリストから地域を選択してください",
        size=20,
        weight=ft.FontWeight.BOLD,
    )
    forecast_grid = ft.ResponsiveRow(spacing=15, run_spacing=15)

    # 地域をクリックしたときの処理
    def on_area_click(code: str, name: str):
        selected_area_title.value = f"{name} ({code}) の天気予報"
        forecast_grid.controls.clear()
        page.update()

        # 404になる一部地域は対応するJSONのコードに変換する
        fetch_code = CODE_MAPPING.get(code, code)

        try:
            res = requests.get(FORECAST_URL.format(code=fetch_code), timeout=10)
            res.raise_for_status()
            data = res.json()

            # 短期予報（data[0]）から日付ごとの最低・最高気温を取得（補完用）
            short_temps = {}
            for ts in data[0].get("timeSeries", []):
                areas = ts.get("areas", [])
                if areas and "temps" in areas[0]:
                    time_defines = ts.get("timeDefines", [])
                    temps = areas[0]["temps"]
                    for td, temp in zip(time_defines, temps):
                        if temp == "":
                            continue
                        d = td[:10]
                        if d not in short_temps:
                            short_temps[d] = {"min": "-", "max": "-"}
                        # T00:00 は朝の最低気温、それ以外（T09:00など）は日中の最高気温
                        if "T00:00" in td:
                            short_temps[d]["min"] = temp
                        else:
                            short_temps[d]["max"] = temp

            # 週間天気予報（data[1]）から日付・天気コード・気温を取得
            weekly = data[1]["timeSeries"]
            dates = weekly[0]["timeDefines"]
            weather_codes = weekly[0]["areas"][0]["weatherCodes"]

            # 気温データ（最低・最高）
            temps_min = weekly[1]["areas"][0].get("tempsMin", [])
            temps_max = weekly[1]["areas"][0].get("tempsMax", [])

            for i in range(len(dates)):
                date_str = dates[i][:10]  # YYYY-MM-DD 形式に切り出し
                w_code = weather_codes[i] if i < len(weather_codes) else ""
                icon, w_text, icon_color = get_weather_info(w_code)

                t_min = temps_min[i] if i < len(temps_min) and temps_min[i] != "" else ""
                t_max = temps_max[i] if i < len(temps_max) and temps_max[i] != "" else ""

                # 週間予報に気温がない場合は短期予報から補完する
                if t_min == "":
                    t_min = short_temps.get(date_str, {}).get("min", "-")
                if t_max == "":
                    t_max = short_temps.get(date_str, {}).get("max", "-")

                card = ft.Container(
                    col={"xs": 12, "sm": 6, "md": 4, "lg": 3},
                    padding=16,
                    bgcolor=ft.Colors.WHITE,
                    border_radius=12,
                    shadow=ft.BoxShadow(
                        blur_radius=8,
                        color=ft.Colors.GREY_300,
                        offset=ft.Offset(0, 2),
                    ),
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=8,
                        controls=[
                            ft.Text(date_str, weight=ft.FontWeight.BOLD, size=15),
                            ft.Icon(icon, size=48, color=icon_color),
                            ft.Text(w_text, size=14),
                            ft.Row(
                                alignment=ft.MainAxisAlignment.CENTER,
                                controls=[
                                    ft.Text(f"{t_min}°C", color=ft.Colors.BLUE, weight=ft.FontWeight.BOLD),
                                    ft.Text("/"),
                                    ft.Text(f"{t_max}°C", color=ft.Colors.RED, weight=ft.FontWeight.BOLD),
                                ],
                            ),
                        ],
                    ),
                )
                forecast_grid.controls.append(card)

        except Exception as ex:
            forecast_grid.controls.append(
                ft.Text(f"天気情報の取得に失敗しました: {ex}", color=ft.Colors.RED)
            )

        page.update()

    # 左側：地域リストを気象庁APIから取得して作成
    area_list_column = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)

    try:
        area_data = requests.get(AREA_URL, timeout=10).json()
        centers = area_data["centers"]
        offices = area_data["offices"]

        for center_code, center_info in centers.items():
            # 各地方に属する都道府県（office）のListTileを作成
            office_tiles = []
            for child_code in center_info.get("children", []):
                if child_code in offices:
                    office_name = offices[child_code]["name"]
                    office_tiles.append(
                        ft.ListTile(
                            title=ft.Text(office_name),
                            subtitle=ft.Text(child_code, size=12, color=ft.Colors.GREY_600),
                            on_click=lambda e, c=child_code, n=office_name: on_area_click(c, n),
                        )
                    )

            # 地方ごとのExpansionTileを作成
            area_list_column.controls.append(
                ft.ExpansionTile(
                    title=ft.Text(center_info["name"], weight=ft.FontWeight.BOLD),
                    subtitle=ft.Text(center_code, size=12),
                    controls=office_tiles,
                )
            )
    except Exception as ex:
        area_list_column.controls.append(
            ft.Text(f"地域リストの取得に失敗しました: {ex}", color=ft.Colors.RED)
        )

    # 画面全体のレイアウト（左：サイドバー、右：メインエリア）
    sidebar = ft.Container(
        width=280,
        bgcolor=ft.Colors.BLUE_GREY_50,
        padding=10,
        content=ft.Column(
            controls=[
                ft.Text("地域を選択", size=16, weight=ft.FontWeight.BOLD),
                ft.Divider(),
                area_list_column,
            ]
        ),
    )

    main_area = ft.Container(
        expand=True,
        bgcolor=ft.Colors.GREY_100,
        padding=20,
        content=ft.Column(
            scroll=ft.ScrollMode.AUTO,
            controls=[
                selected_area_title,
                ft.Divider(),
                forecast_grid,
            ],
        ),
    )

    page.add(
        ft.Row(
            expand=True,
            spacing=0,
            controls=[sidebar, main_area],
        )
    )


ft.run(main)