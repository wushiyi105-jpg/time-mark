"""CLI 入口：python -m time_mark web / demo。"""
import json

import typer
import uvicorn

from time_mark.adapters.db import init_db
from time_mark.app.review import current_result, ensure_project
from time_mark.domain.anchors import timecode

app = typer.Typer(help="Time Mark：按视频版本落点的审片意见")


@app.command()
def web(host: str = "127.0.0.1", port: int = 8000) -> None:
    """启动 Web 审片台。"""
    init_db()
    uvicorn.run("time_mark.iface.web:app", host=host, port=port, reload=False)


@app.command()
def demo(json_out: bool = False) -> None:
    """读取当前项目，输出所选版本的修改单摘要。"""
    project = ensure_project()
    result = current_result(project, project.get("selected_version"))
    if json_out:
        typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
        return
    typer.echo(result["summary"])
    selected = next(v for v in project["versions"] if v["id"] == result["selected_version"])
    typer.echo(f"\n选中版本 {result['selected_version']}；视频时长 {timecode(selected['duration_ms'])}")
    for section in result["sections"]:
        typer.echo(f"\n## {section['heading']}")
        if section.get("type") == "table":
            for row in section["rows"]:
                typer.echo(" | ".join(str(v) for v in row))
        elif section.get("type") == "list":
            for item in section.get("items", []):
                typer.echo(f"- {item}")


if __name__ == "__main__":
    app()
