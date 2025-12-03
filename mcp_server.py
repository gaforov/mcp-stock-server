"""
MCP Stock Query Server
Provides stock price data through MCP protocol with Yahoo Finance API and CSV fallback
"""

import asyncio
import csv
from typing import Any
from mcp.server.models import InitializationOptions
from mcp.server import NotificationOptions, Server
import mcp.server.stdio
import mcp.types as types

# Try to import yfinance, but make it optional
try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False
    print("Warning: yfinance not installed. Will use CSV fallback only.")

# Initialize MCP server
server = Server("stock-server")

# Path to local CSV fallback data
CSV_FILE = "stocks_data.csv"


def get_stock_price_from_csv(symbol: str) -> dict[str, Any] | None:
    """
    Retrieve stock price from local CSV file
    
    Args:
        symbol: Stock ticker symbol
        
    Returns:
        Dictionary with price and source information, or None if not found
    """
    try:
        with open(CSV_FILE, 'r') as file:
            reader = csv.DictReader(file)
            for row in reader:
                if row['symbol'].upper() == symbol.upper():
                    return {
                        'symbol': symbol.upper(),
                        'price': float(row['price']),
                        'source': 'CSV',
                        'last_updated': row.get('last_updated', 'Unknown')
                    }
    except FileNotFoundError:
        print(f"CSV file {CSV_FILE} not found")
    except Exception as e:
        print(f"Error reading CSV: {e}")
    return None


def get_stock_price_from_yahoo(symbol: str) -> dict[str, Any] | None:
    """
    Retrieve stock price from Yahoo Finance API
    
    Args:
        symbol: Stock ticker symbol
        
    Returns:
        Dictionary with price and source information, or None if unavailable
    """
    if not YFINANCE_AVAILABLE:
        return None
        
    try:
        ticker = yf.Ticker(symbol)
        
        # Try multiple methods to get the price
        price = None
        company_name = symbol
        
        # Method 1: Try info dict
        try:
            info = ticker.info
            price = info.get('currentPrice') or info.get('regularMarketPrice') or info.get('previousClose')
            company_name = info.get('shortName', symbol)
        except Exception as e:
            print(f"Info method failed for {symbol}: {e}")
        
        # Method 2: Try historical data if info failed
        if not price:
            try:
                hist = ticker.history(period='1d')
                if not hist.empty:
                    price = hist['Close'].iloc[-1]
                    print(f"Using historical data for {symbol}")
            except Exception as e:
                print(f"Historical method failed for {symbol}: {e}")
        
        if price:
            return {
                'symbol': symbol.upper(),
                'price': float(price),
                'source': 'Yahoo Finance',
                'company_name': company_name
            }
    except Exception as e:
        print(f"Yahoo Finance error for {symbol}: {e}")
    return None


@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """
    List available stock query tools
    
    Returns:
        List of available MCP tools
    """
    return [
        types.Tool(
            name="get_stock_price",
            description="Get the current stock price for a given ticker symbol. "
                       "Tries Yahoo Finance first, falls back to local CSV data.",
            inputSchema={
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "Stock ticker symbol (e.g., AAPL, MSFT, GOOGL)",
                    }
                },
                "required": ["symbol"],
            },
        ),
        types.Tool(
            name="compare_stocks",
            description="Compare prices between two stock symbols. "
                       "Returns which stock is higher/lower and by how much.",
            inputSchema={
                "type": "object",
                "properties": {
                    "symbol1": {
                        "type": "string",
                        "description": "First stock ticker symbol",
                    },
                    "symbol2": {
                        "type": "string",
                        "description": "Second stock ticker symbol",
                    }
                },
                "required": ["symbol1", "symbol2"],
            },
        ),
    ]


@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    """
    Handle tool execution requests
    
    Args:
        name: Tool name to execute
        arguments: Tool arguments
        
    Returns:
        List of response content
    """
    if not arguments:
        raise ValueError("Missing arguments")

    if name == "get_stock_price":
        symbol = arguments.get("symbol")
        if not symbol:
            raise ValueError("Missing required argument: symbol")
        
        # Try Yahoo Finance first
        result = get_stock_price_from_yahoo(symbol)
        
        # Fall back to CSV if Yahoo Finance fails
        if not result:
            result = get_stock_price_from_csv(symbol)
        
        if result:
            message = (
                f"Stock: {result['symbol']}\n"
                f"Price: ${result['price']:.2f}\n"
                f"Source: {result['source']}"
            )
            if 'company_name' in result:
                message = f"Company: {result['company_name']}\n" + message
            if 'last_updated' in result:
                message += f"\nLast Updated: {result['last_updated']}"
        else:
            message = f"Could not retrieve price for {symbol}. Check symbol or add to {CSV_FILE}."
        
        return [types.TextContent(type="text", text=message)]

    elif name == "compare_stocks":
        symbol1 = arguments.get("symbol1")
        symbol2 = arguments.get("symbol2")
        
        if not symbol1 or not symbol2:
            raise ValueError("Missing required arguments: symbol1 and symbol2")
        
        # Get prices for both stocks
        result1 = get_stock_price_from_yahoo(symbol1) or get_stock_price_from_csv(symbol1)
        result2 = get_stock_price_from_yahoo(symbol2) or get_stock_price_from_csv(symbol2)
        
        if not result1:
            message = f"Could not retrieve price for {symbol1}"
        elif not result2:
            message = f"Could not retrieve price for {symbol2}"
        else:
            price1 = result1['price']
            price2 = result2['price']
            diff = abs(price1 - price2)
            percent_diff = (diff / min(price1, price2)) * 100
            
            if price1 > price2:
                comparison = f"{result1['symbol']} (${price1:.2f}) is higher than {result2['symbol']} (${price2:.2f})"
            elif price2 > price1:
                comparison = f"{result2['symbol']} (${price2:.2f}) is higher than {result1['symbol']} (${price1:.2f})"
            else:
                comparison = f"{result1['symbol']} and {result2['symbol']} are at the same price (${price1:.2f})"
            
            message = (
                f"{comparison}\n"
                f"Difference: ${diff:.2f} ({percent_diff:.2f}%)\n"
                f"Sources: {result1['source']} / {result2['source']}"
            )
        
        return [types.TextContent(type="text", text=message)]

    else:
        raise ValueError(f"Unknown tool: {name}")


async def main():
    """Run the MCP server"""
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="stock-server",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


if __name__ == "__main__":
    asyncio.run(main())
