from mcp.server.fastmcp import FastMCP
from .checks import analyze
from .flows import analyze_flow

server = FastMCP("soc-validation")


@server.tool()
def check_samples(trace:dict) -> dict:
    """Validate supplied telemetry without accessing any host device."""
    return analyze(trace)


@server.tool()
def check_lifecycle(trace:dict) -> dict:
    """Check one supplied boot or sleep timeline."""
    return analyze_flow(trace)


if __name__ == "__main__":
    server.run(transport="stdio")
