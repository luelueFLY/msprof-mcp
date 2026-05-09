"""
MSProf Analyze Command Tool for performance bottleneck analysis.
"""

import json
import logging
import os
import subprocess
import time
from typing import Literal

logger = logging.getLogger(__name__)
TIMEOUT_SECONDS = 3000


def _log_subprocess_streams(stdout: str, stderr: str) -> None:
    """Write full subprocess streams to the debug log."""
    if stdout:
        logger.info("Subprocess stdout begin\n%s\nSubprocess stdout end", stdout)
    else:
        logger.info("Subprocess stdout is empty")

    if stderr:
        logger.info("Subprocess stderr begin\n%s\nSubprocess stderr end", stderr)
    else:
        logger.info("Subprocess stderr is empty")


class MsProfAnalyzer:
    """
    Wrapper for msprof-analyze advisor command.
    
    This tool executes msprof-analyze and returns the raw command output
    without any filtering or processing.
    """
    
    def msprof_analyze_advisor(
        self,
        profiler_data_dir: str,
        mode: Literal["all", "computation", "schedule"] = "all",
    ) -> str:
        """
        Execute msprof-analyze advisor command and return raw output.
        
        SCOPE:
        - Executes `msprof-analyze advisor` command on Ascend Profiler data.
        - Returns raw command output without any processing.
        
        CAPABILITIES:
        - Comprehensive performance analysis (computation + schedule bottlenecks)
        - Returns complete, unfiltered command output for LLM analysis
        - Detailed error reporting with context
        
        PARAMETERS:
        - profiler_data_dir: Absolute path to the profiling data directory
        - mode: Analysis mode (default: "all")
            * "all": Recommended. Comprehensive analysis (computation + schedule).
                     DO NOT call "computation" or "schedule" separately if using "all".
            * "computation": Analyze only calculation bottlenecks.
            * "schedule": Analyze only scheduling bottlenecks.
        
        OUTPUT:
        Returns JSON string with:
        - execution_info: Command execution metadata (command, directory, mode, status)
        - stdout: Complete stdout from the command (unfiltered)
        - stderr: Complete stderr from the command (if any)
        - error: Error information (if execution failed)
        
        USAGE EXAMPLES:
        - "分析 /path/to/data 目录下的性能数据，找出主要瓶颈"
        - "对 /path/to/profiler/data 执行全面的性能分析"
        - "检查 /path/to/data 的计算瓶颈"
        """
        # Validate input directory
        if not profiler_data_dir:
            return json.dumps({
                "error": "INVALID_PARAMETER",
                "message": "profiler_data_dir cannot be empty",
                "execution_info": {
                    "directory": profiler_data_dir,
                    "mode": mode,
                    "status": "failed"
                }
            }, indent=2)
        
        if not os.path.exists(profiler_data_dir):
            return json.dumps({
                "error": "DIRECTORY_NOT_FOUND",
                "message": f"Profiler data directory does not exist: {profiler_data_dir}",
                "execution_info": {
                    "directory": profiler_data_dir,
                    "mode": mode,
                    "status": "failed"
                }
            }, indent=2)
        
        if not os.path.isdir(profiler_data_dir):
            return json.dumps({
                "error": "NOT_A_DIRECTORY",
                "message": f"Path is not a directory: {profiler_data_dir}",
                "execution_info": {
                    "directory": profiler_data_dir,
                    "mode": mode,
                    "status": "failed"
                }
            }, indent=2)
        
        # Construct command
        cmd = ["msprof-analyze", "advisor", mode, "-d", profiler_data_dir, "--stdout"]
        tool_start = time.monotonic()
        env_summary = {
            "cwd": os.getcwd(),
            "home": os.environ.get("HOME", ""),
            "path": os.environ.get("PATH", ""),
            "ld_library_path": os.environ.get("LD_LIBRARY_PATH", ""),
            "ascend_home_path": os.environ.get("ASCEND_HOME_PATH", ""),
            "ascend_toolkit_home": os.environ.get("ASCEND_TOOLKIT_HOME", ""),
            "pythonioencoding": os.environ.get("PYTHONIOENCODING", ""),
            "lang": os.environ.get("LANG", ""),
        }
        logger.info(
            "msprof_analyze_advisor start directory=%s mode=%s cwd=%s",
            profiler_data_dir,
            mode,
            env_summary["cwd"],
        )
        
        try:
            before_subprocess = time.monotonic()
            logger.info("Executing command: %s", " ".join(cmd))
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
                timeout=TIMEOUT_SECONDS,
                stdin=subprocess.DEVNULL,
            )
            after_subprocess = time.monotonic()
            _log_subprocess_streams(result.stdout, result.stderr)
            
            # Build response with raw output (no processing)
            response = {
                "execution_info": {
                    "command": " ".join(cmd),
                    "directory": profiler_data_dir,
                    "mode": mode,
                    "status": "success",
                    "return_code": result.returncode,
                    "elapsed_seconds": round(time.monotonic() - tool_start, 3),
                    "subprocess_elapsed_seconds": round(
                        after_subprocess - before_subprocess, 3
                    ),
                },
                "environment_summary": env_summary,
                "stdout": result.stdout,
                "stderr": result.stderr
            }
            after_json = time.monotonic()
            logger.info(
                "msprof_analyze_advisor success parent_pid=%s return_code=%s subprocess_elapsed=%.3fs total_elapsed=%.3fs json_elapsed=%.3fs stdout_len=%s stderr_len=%s",
                os.getpid(),
                result.returncode,
                after_subprocess - before_subprocess,
                after_json - tool_start,
                after_json - after_subprocess,
                len(result.stdout),
                len(result.stderr),
            )
            
            return json.dumps(response, indent=2, ensure_ascii=False)
            
        except subprocess.TimeoutExpired as e:
            logger.error(
                "Command timeout after %s seconds parent_pid=%s elapsed=%.3fs command=%s stdout_len=%s stderr_len=%s",
                TIMEOUT_SECONDS,
                os.getpid(),
                time.monotonic() - tool_start,
                " ".join(cmd),
                len(e.stdout or ""),
                len(e.stderr or ""),
            )
            _log_subprocess_streams(e.stdout or "", e.stderr or "")
            return json.dumps({
                "error": "EXECUTION_TIMEOUT",
                "message": (
                    f"msprof-analyze command timed out after {TIMEOUT_SECONDS} seconds"
                ),
                "execution_info": {
                    "command": " ".join(cmd),
                    "directory": profiler_data_dir,
                    "mode": mode,
                    "status": "timeout",
                    "elapsed_seconds": round(time.monotonic() - tool_start, 3),
                },
                "environment_summary": env_summary,
            }, indent=2)
            
        except subprocess.CalledProcessError as e:
            logger.error(
                "Command failed parent_pid=%s return_code=%s elapsed=%.3fs stderr=%s",
                os.getpid(),
                e.returncode,
                time.monotonic() - tool_start,
                e.stderr,
            )
            _log_subprocess_streams(e.stdout or "", e.stderr or "")
            return json.dumps({
                "error": "EXECUTION_FAILED",
                "message": f"msprof-analyze command failed with return code {e.returncode}",
                "execution_info": {
                    "command": " ".join(cmd),
                    "directory": profiler_data_dir,
                    "mode": mode,
                    "status": "failed",
                    "return_code": e.returncode,
                    "elapsed_seconds": round(time.monotonic() - tool_start, 3),
                },
                "environment_summary": env_summary,
                "stdout": e.stdout if e.stdout else "",
                "stderr": e.stderr if e.stderr else ""
            }, indent=2)
            
        except FileNotFoundError:
            logger.error("msprof-analyze command not found in PATH")
            return json.dumps({
                "error": "COMMAND_NOT_FOUND",
                "message": "msprof-analyze command not found. Please ensure MSProf is installed and in your PATH.",
                "execution_info": {
                    "command": " ".join(cmd),
                    "directory": profiler_data_dir,
                    "mode": mode,
                    "status": "failed",
                    "elapsed_seconds": round(time.monotonic() - tool_start, 3),
                },
                "environment_summary": env_summary,
                "troubleshooting": [
                    "Check if MSProf is installed: which msprof-analyze",
                    "Verify PATH environment variable includes MSProf bin directory",
                    "Install MSProf if not present"
                ]
            }, indent=2)
            
        except Exception as e:
            logger.error(f"Unexpected error executing msprof-analyze: {e}", exc_info=True)
            return json.dumps({
                "error": "UNEXPECTED_ERROR",
                "message": f"Unexpected error: {str(e)}",
                "execution_info": {
                    "command": " ".join(cmd),
                    "directory": profiler_data_dir,
                    "mode": mode,
                    "status": "failed",
                    "elapsed_seconds": round(time.monotonic() - tool_start, 3),
                },
                "environment_summary": env_summary,
            }, indent=2)


# Create singleton instance
_analyzer = MsProfAnalyzer()


def msprof_analyze_advisor(
    profiler_data_dir: str,
    mode: Literal["all", "computation", "schedule"] = "all",
) -> str:
    """
    Execute msprof-analyze advisor command and return raw output.
    
    SCOPE:
    - Executes `msprof-analyze advisor` command on Ascend Profiler data.
    - Returns raw command output without any processing.
    
    CAPABILITIES:
    - Comprehensive performance analysis (computation + schedule bottlenecks)
    - Returns complete, unfiltered command output for LLM analysis
    - Detailed error reporting with context
    
    PARAMETERS:
    - profiler_data_dir: Absolute path to the profiling data directory
    - mode: Analysis mode (default: "all")
        * "all": Recommended. Comprehensive analysis (computation + schedule).
                 DO NOT call "computation" or "schedule" separately if using "all".
        * "computation": Analyze only calculation bottlenecks.
        * "schedule": Analyze only scheduling bottlenecks.
    
    OUTPUT:
    Returns JSON string with:
    - execution_info: Command execution metadata (command, directory, mode, status)
    - stdout: Complete stdout from the command (unfiltered)
    - stderr: Complete stderr from the command (if any)
    - error: Error information (if execution failed)
    
    USAGE EXAMPLES:
    - "分析 /path/to/data 目录下的性能数据，找出主要瓶颈"
    - "对 /path/to/profiler/data 执行全面的性能分析"
    - "检查 /path/to/data 的计算瓶颈"
    """
    return _analyzer.msprof_analyze_advisor(profiler_data_dir, mode)


if __name__ == "__main__":
    res = msprof_analyze_advisor("/Users/weizhang/Downloads/kv_cache_type_page_seqlen_1024_bs_1_profile_count_0", "all")
    print(res)
