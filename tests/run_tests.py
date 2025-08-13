"""
测试运行脚本
提供多种测试运行模式和报告生成
"""

import pytest
import sys
import os
from pathlib import Path
import argparse

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def run_unit_tests(coverage=False, verbose=False):
    """运行单元测试"""
    args = []
    
    if verbose:
        args.extend(["-v", "-s"])
    
    if coverage:
        args.extend([
            "--cov=services",
            "--cov=main",
            "--cov-report=html",
            "--cov-report=term-missing",
            "--cov-report=xml"
        ])
    
    # 添加测试文件
    test_files = [
        "tests/test_agents.py",
        "tests/test_tools.py", 
        "tests/test_workflows.py",
        "tests/test_knowledge.py",
        "tests/test_api.py"
    ]
    
    args.extend(test_files)
    
    # 运行测试
    exit_code = pytest.main(args)
    return exit_code


def run_specific_tests(test_pattern, verbose=False):
    """运行特定模式的测试"""
    args = ["-k", test_pattern]
    
    if verbose:
        args.extend(["-v", "-s"])
    
    args.append("tests/")
    
    exit_code = pytest.main(args)
    return exit_code


def run_integration_tests(verbose=False):
    """运行集成测试"""
    args = ["-m", "integration"]
    
    if verbose:
        args.extend(["-v", "-s"])
    
    args.append("tests/")
    
    exit_code = pytest.main(args)
    return exit_code


def run_performance_tests(verbose=False):
    """运行性能测试"""
    args = ["-m", "performance"]
    
    if verbose:
        args.extend(["-v", "-s"])
    
    args.append("tests/")
    
    exit_code = pytest.main(args)
    return exit_code


def generate_test_report():
    """生成测试报告"""
    args = [
        "--html=tests/reports/test_report.html",
        "--self-contained-html",
        "--cov=services",
        "--cov=main",
        "--cov-report=html:tests/reports/coverage",
        "tests/"
    ]
    
    # 确保报告目录存在
    reports_dir = Path("tests/reports")
    reports_dir.mkdir(exist_ok=True)
    
    exit_code = pytest.main(args)
    
    print(f"\n测试报告已生成:")
    print(f"  - HTML报告: {reports_dir}/test_report.html")
    print(f"  - 覆盖率报告: {reports_dir}/coverage/index.html")
    
    return exit_code


def check_test_environment():
    """检查测试环境"""
    print("检查测试环境...")
    
    # 检查必要的包
    required_packages = [
        "pytest",
        "pytest-asyncio", 
        "pytest-cov",
        "pytest-html",
        "httpx"
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package.replace("-", "_"))
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print(f"缺少测试依赖包: {', '.join(missing_packages)}")
        print("请运行: pip install pytest pytest-asyncio pytest-cov pytest-html httpx")
        return False
    
    # 检查测试文件
    test_files = [
        "tests/test_agents.py",
        "tests/test_tools.py",
        "tests/test_workflows.py", 
        "tests/test_knowledge.py",
        "tests/test_api.py"
    ]
    
    missing_files = []
    for test_file in test_files:
        if not Path(test_file).exists():
            missing_files.append(test_file)
    
    if missing_files:
        print(f"缺少测试文件: {', '.join(missing_files)}")
        return False
    
    print("✅ 测试环境检查通过")
    return True


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="HKEX Agent System 测试运行器")
    
    parser.add_argument(
        "--mode",
        choices=["unit", "integration", "performance", "specific", "report", "all"],
        default="unit",
        help="测试运行模式"
    )
    
    parser.add_argument(
        "--pattern",
        type=str,
        help="特定测试模式的匹配模式"
    )
    
    parser.add_argument(
        "--coverage",
        action="store_true",
        help="生成覆盖率报告"
    )
    
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="详细输出"
    )
    
    parser.add_argument(
        "--check-env",
        action="store_true",
        help="检查测试环境"
    )
    
    args = parser.parse_args()
    
    # 检查测试环境
    if args.check_env or not check_test_environment():
        if args.check_env:
            return 0
        else:
            return 1
    
    print(f"运行模式: {args.mode}")
    
    if args.mode == "unit":
        exit_code = run_unit_tests(coverage=args.coverage, verbose=args.verbose)
    elif args.mode == "integration":
        exit_code = run_integration_tests(verbose=args.verbose)
    elif args.mode == "performance":
        exit_code = run_performance_tests(verbose=args.verbose)
    elif args.mode == "specific":
        if not args.pattern:
            print("特定模式需要提供 --pattern 参数")
            return 1
        exit_code = run_specific_tests(args.pattern, verbose=args.verbose)
    elif args.mode == "report":
        exit_code = generate_test_report()
    elif args.mode == "all":
        print("运行所有测试...")
        exit_code = run_unit_tests(coverage=True, verbose=args.verbose)
        if exit_code == 0:
            print("单元测试通过，运行集成测试...")
            integration_exit = run_integration_tests(verbose=args.verbose)
            if integration_exit != 0:
                exit_code = integration_exit
    
    if exit_code == 0:
        print("✅ 所有测试通过")
    else:
        print("❌ 测试失败")
    
    return exit_code


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
