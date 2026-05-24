#!/usr/bin/env python3
"""
TDX API 服务器
提供股票数据接口，支持 K 线数据、实时行情等
使用 FastAPI 框架和数据源自动切换机制
"""

import os
import sys
from datetime import datetime
from typing import Optional, List, Dict
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
import uvicorn

from data_source_manager import DataSourceManager

data_manager = DataSourceManager()

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("=" * 60)
    print("TDX API 服务器启动")
    print("=" * 60)
    print(f"服务地址: http://0.0.0.0:5000")
    print(f"API 文档: http://0.0.0.0:5000/docs")
    print("=" * 60)
    yield
    print("TDX API 服务器关闭")

app = FastAPI(
    title="TDX股票数据API",
    description="提供股票K线数据和实时行情接口",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def normalize_stock_code(code: str) -> str:
    """标准化股票代码"""
    code = code.strip().upper()

    if code.startswith(('SH', 'SZ', 'BJ')):
        return code

    if len(code) == 6 and code.isdigit():
        if code.startswith(('4', '8', '9')):
            return f"BJ{code}"
        elif code.startswith(('6', '5')):
            return f"SH{code}"
        else:
            return f"SZ{code}"

    return code

@app.get("/api/health", response_class=PlainTextResponse)
async def health_check():
    """健康检查接口"""
    return "OK"

@app.get("/api/kline")
async def get_kline(
    code: str = Query(..., description="股票代码，如 000001 或 SH600000"),
    type: str = Query("day", description="K线类型: day, week, month")
):
    """
    获取K线数据

    Args:
        code: 股票代码
        type: K线类型
    """
    try:
        normalized_code = normalize_stock_code(code)
        symbol = normalized_code[-6:]
        print(f"K线请求: code={code}, normalized={normalized_code}, type={type}")

        period_map = {
            "day": "daily",
            "week": "weekly",
            "month": "monthly"
        }
        period = period_map.get(type, "daily")

        df = data_manager.get_stock_hist_data(symbol=symbol, adjust='qfq')

        if df is None or len(df) == 0:
            return {
                "code": 404,
                "message": f"未找到股票 {code} 的数据",
                "data": None
            }

        records = []
        for _, row in df.iterrows():
            record = {
                "date": str(row.get("date", "")),
                "open": float(row.get("open", row.get("开盘", 0))),
                "high": float(row.get("high", row.get("最高", 0))),
                "low": float(row.get("low", row.get("最低", 0))),
                "close": float(row.get("close", row.get("收盘", 0))),
                "volume": float(row.get("volume", row.get("成交量", 0)))
            }
            records.append(record)

        return {
            "code": 0,
            "message": "success",
            "data": {
                "code": code,
                "name": normalized_code,
                "type": type,
                "count": len(records),
                "List": records
            }
        }

    except Exception as e:
        print(f"错误: {e}")
        return {
            "code": 500,
            "message": f"获取数据失败: {str(e)}",
            "data": None
        }

@app.get("/api/quote")
async def get_quote(code: str = Query(..., description="股票代码")):
    """获取实时行情"""
    try:
        normalized_code = normalize_stock_code(code)
        symbol = normalized_code[-6:]
        print(f"行情请求: code={code}, normalized={normalized_code}")

        quotes = data_manager.get_realtime_quotes(symbol)

        if not quotes:
            return {
                "code": 404,
                "message": f"未找到股票 {code}",
                "data": None
            }

        return {
            "code": 0,
            "message": "success",
            "data": quotes
        }

    except Exception as e:
        print(f"行情错误: {e}")
        return {
            "code": 500,
            "message": f"获取行情失败: {str(e)}",
            "data": None
        }

@app.get("/api/stock-info")
async def get_stock_info(code: str = Query(..., description="股票代码")):
    """获取股票基本信息"""
    try:
        normalized_code = normalize_stock_code(code)
        symbol = normalized_code[-6:]
        print(f"股票信息请求: code={code}, normalized={normalized_code}")

        info = data_manager.get_stock_basic_info(symbol)

        return {
            "code": 0,
            "message": "success",
            "data": info
        }

    except Exception as e:
        print(f"股票信息错误: {e}")
        return {
            "code": 500,
            "message": f"获取信息失败: {str(e)}",
            "data": None
        }

@app.get("/")
async def root():
    """根路径"""
    return {
        "name": "TDX Stock API",
        "version": "1.0.0",
        "status": "running",
        "data_sources": {
            "akshare": "available",
            "tushare": "available" if data_manager.tushare_available else "unavailable",
            "pywencai": "available" if data_manager.pywencai_available else "unavailable"
        },
        "endpoints": {
            "health": "/api/health",
            "kline": "/api/kline?code=000001&type=day",
            "quote": "/api/quote?code=000001",
            "stock_info": "/api/stock-info?code=000001",
            "docs": "/docs"
        }
    }

if __name__ == "__main__":
    print("启动 TDX API 服务器...")
    uvicorn.run(
        "tdx_api_server:app",
        host="0.0.0.0",
        port=5000,
        reload=False,
        log_level="info"
    )