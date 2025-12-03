"""
MCP Stock Query Client (Simplified)
Interactive client for stock queries without AI dependency
Works with GitHub Copilot or direct command input
"""

import asyncio
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Server configuration - use the same Python executable that's running this script
server_params = StdioServerParameters(
    command=sys.executable,  # Use current Python interpreter
    args=["mcp_server.py"],
    cwd=os.path.dirname(os.path.abspath(__file__))  # Auto-detect project directory
)


def parse_query(query: str) -> tuple[str, dict] | None:
    """
    Simple query parser to extract tool name and arguments
    Handles common stock query patterns without AI
    
    Args:
        query: User's natural language query
        
    Returns:
        Tuple of (tool_name, arguments) or None if not understood
    """
    query_lower = query.lower().strip()
    
    # Pattern 1: Compare queries
    compare_keywords = ['compare', 'vs', 'versus', 'difference between']
    if any(keyword in query_lower for keyword in compare_keywords):
        # Extract stock symbols (look for uppercase words or common patterns)
        words = query.upper().split()
        symbols = [w.strip('.,?!()') for w in words if w.strip('.,?!()').isalpha() and len(w) <= 5]
        
        # Filter common words
        common_words = {'COMPARE', 'VS', 'VERSUS', 'AND', 'THE', 'STOCK', 'STOCKS', 'PRICE', 'PRICES', 'OF', 'TO', 'WITH'}
        symbols = [s for s in symbols if s not in common_words]
        
        if len(symbols) >= 2:
            return ("compare_stocks", {"symbol1": symbols[0], "symbol2": symbols[1]})
    
    # Pattern 2: Single stock price query
    price_keywords = ['price', 'cost', 'value', 'worth', 'quote', 'trading at']
    if any(keyword in query_lower for keyword in price_keywords) or '?' in query:
        # Extract stock symbol
        words = query.upper().split()
        symbols = [w.strip('.,?!()\'\"') for w in words if w.strip('.,?!()\'\"').isalpha() and len(w) <= 5]
        
        # Filter common words
        common_words = {'WHAT', 'IS', 'THE', 'WHATS', 'GET', 'SHOW', 'PRICE', 'OF', 'FOR', 'STOCK', 'A', 'AN'}
        symbols = [s for s in symbols if s not in common_words]
        
        if symbols:
            return ("get_stock_price", {"symbol": symbols[0]})
    
    # Pattern 3: Direct symbol lookup (if query is just a symbol)
    if len(query_lower.split()) == 1 and query.isalpha() and len(query) <= 5:
        return ("get_stock_price", {"symbol": query.upper()})
    
    return None


async def run_stock_query():
    """Main interactive loop for stock queries"""
    print("=" * 60)
    print("🔍 MCP Stock Query System (Simplified)")
    print("=" * 60)
    print("\nExamples:")
    print("  • What's the price of Apple? (or: AAPL)")
    print("  • Compare Apple and Microsoft")
    print("  • Get TSLA price")
    print("\nType 'quit' or 'exit' to stop\n")
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # Initialize the connection
            await session.initialize()
            
            # List available tools
            tools = await session.list_tools()
            print(f"✓ Connected to MCP server")
            print(f"✓ Available tools: {', '.join(tool.name for tool in tools.tools)}\n")
            
            while True:
                try:
                    # Get user input
                    user_query = input("📊 Stock Query → ").strip()
                    
                    if not user_query:
                        continue
                    
                    # Check for exit commands
                    if user_query.lower() in ['quit', 'exit', 'bye', 'q']:
                        print("\n👋 Goodbye!")
                        break
                    
                    # Parse the query
                    parsed = parse_query(user_query)
                    
                    if not parsed:
                        print("❌ Couldn't understand query. Try:")
                        print("   - 'price of AAPL' or just 'AAPL'")
                        print("   - 'compare AAPL and MSFT'\n")
                        continue
                    
                    tool_name, arguments = parsed
                    print(f"   → Calling {tool_name} with {arguments}")
                    
                    # Call the tool
                    result = await session.call_tool(tool_name, arguments=arguments)
                    
                    # Display result
                    print("\n" + "─" * 60)
                    for content in result.content:
                        if hasattr(content, 'text'):
                            print(content.text)
                    print("─" * 60 + "\n")
                    
                except KeyboardInterrupt:
                    print("\n\n👋 Goodbye!")
                    break
                except Exception as e:
                    print(f"❌ Error: {e}\n")


async def main():
    """Entry point"""
    try:
        await run_stock_query()
    except Exception as e:
        print(f"❌ Failed to connect to MCP server: {e}")
        print("\nTroubleshooting:")
        print("  1. Make sure mcp_server.py is in the same directory")
        print("  2. Ensure Python packages are installed: pip install -r requirements.txt")
        print("  3. Check that Python is in your system PATH")


if __name__ == "__main__":
    asyncio.run(main())
