
"""
FastMCP server entry point.
"""

import logging
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from .tools.msprof_analyze_cmd import msprof_analyze_advisor
from .tools.trace_view.trace_view_analyze import TraceViewAnalyzeTool
from .tools.csv_analyze import KernelDetailsAnalyzer, OpStatisticAnalyzer, GenericCsvAnalyzer
from .tools.json_analyze import ProfilerInfoAnalyzer, CommunicationMatrixAnalyzer
from .tools.db_query import execute_sql, execute_sql_to_csv
# Import other tools here as needed in the future

_LOGGING_CONFIGURED = False
logger = logging.getLogger(__name__)


def configure_logging() -> Path:
    """Configure stderr + file logging for MCP subprocess debugging."""
    global _LOGGING_CONFIGURED

    repo_root = Path(__file__).resolve().parents[2]
    log_path = repo_root / "msprof-mcp.log"

    if _LOGGING_CONFIGURED:
        return log_path

    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s"
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    has_stream_handler = any(
        isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler)
        for handler in root_logger.handlers
    )
    has_file_handler = any(
        isinstance(handler, logging.FileHandler)
        and Path(getattr(handler, "baseFilename", "")).resolve() == log_path.resolve()
        for handler in root_logger.handlers
    )

    if not has_stream_handler:
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(logging.INFO)
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)

    if not has_file_handler:
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    _LOGGING_CONFIGURED = True
    root_logger.info("msprof-mcp logging initialized: %s", log_path)
    return log_path


def create_server() -> FastMCP:
    # Create an MCP server
    mcp = FastMCP("msprof_mcp")

    # Register tools
    mcp.tool()(msprof_analyze_advisor)

    # Initialize trace view analysis tool and register its methods
    trace_view_tool = TraceViewAnalyzeTool()
    mcp.tool()(trace_view_tool.find_slices)
    mcp.tool()(trace_view_tool.execute_sql_query)
    mcp.tool()(trace_view_tool.analyze_overlap)

    # # Initialize CSV analysis tools and register their methods
    # csv_analyzer = KernelDetailsAnalyzer()
    # mcp.tool()(csv_analyzer.analyze_kernel_details)
    # mcp.tool()(csv_analyzer.get_operator_details)

    # op_stat_analyzer = OpStatisticAnalyzer()
    # mcp.tool()(op_stat_analyzer.analyze_op_statistic)
    # mcp.tool()(op_stat_analyzer.get_op_type_details)

    generic_csv_analyzer = GenericCsvAnalyzer()
    mcp.tool()(generic_csv_analyzer.get_csv_info)
    mcp.tool()(generic_csv_analyzer.search_csv_by_field)
    
    profiler_info_analyzer = ProfilerInfoAnalyzer()
    mcp.tool()(profiler_info_analyzer.get_profiler_config)

    # comm_matrix_analyzer = CommunicationMatrixAnalyzer()
    # mcp.tool()(comm_matrix_analyzer.analyze_communication)

    mcp.tool()(execute_sql)
    mcp.tool()(execute_sql_to_csv)

    return mcp


def main():
    log_path = configure_logging()
    logger.info("Starting msprof-mcp stdio server, log_path=%s", log_path)
    mcp = create_server()
    mcp.run(transport="stdio")

if __name__ == "__main__":
    main()
