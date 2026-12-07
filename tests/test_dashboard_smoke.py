from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_dashboard_renders_login_without_script_errors():
    app_path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "main_dashboard.py"
    app = AppTest.from_file(str(app_path), default_timeout=30)
    app.run()
    assert len(app.exception) == 0, [x.message for x in app.exception]
    assert any("ورود" in item.value for item in app.title)
