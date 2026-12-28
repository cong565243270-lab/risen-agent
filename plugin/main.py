"""Original Octop plugin. Runtime identity is supplied by the host, never by the model."""


def freight_lookup(reference: str) -> str:
    """根据员工提供的公司订单号或承运商运单号查询真实分件轨迹。仅传入完整单号。"""
    from freight.api import tool

    return tool("tracking", reference)


def freight_rules(question: str, destination: str = "") -> str:
    """搜索有效的物流资料与版本。不得向客户透露内部规则。"""
    from freight.api import tool

    return tool("policy", question, destination)


def freight_queue() -> str:
    """读取物流工单队列汇总，列出尚未结案的异常。"""
    from freight.api import tool

    return tool("ticket", "")


def setup(ctx):
    for fn in (freight_lookup, freight_rules, freight_queue):
        ctx.tool(fn.__name__, fn, description=fn.__doc__)
