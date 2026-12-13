"""标签规整：给笔记打的标签统一成小写、用连字符连接。"""


def normalize(tag: str) -> str:
    """去掉首尾空白，转小写，空格换成连字符。"""
    return tag.strip().lower().replace(" ", "-")


def parse(text: str) -> list[str]:
    """把逗号分隔的一串标签拆开并规整，丢掉空的。"""
    return [normalize(t) for t in text.split(",") if t.strip()]
