import logging
import os
from strands import Agent
from strands.tools.mcp import MCPClient
from bedrock_agentcore import BedrockAgentCoreApp
from mcp.client.streamable_http import streamablehttp_client

name = 'strandsagent_procurepay'
logging.getLogger(name).setLevel(logging.INFO)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s (%(name)s) [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler()]
)
app = BedrockAgentCoreApp()

gateway_url = os.getenv('GATEWAY_URL')
bearer_token = os.getenv('BEARER_TOKEN')
    
headers = {"authorization": f"Bearer {bearer_token}", "content-type": "application/json"}

# Create an MCP Client pointing to the Gateway
mcp_client = MCPClient(lambda: streamablehttp_client(gateway_url, headers={"Authorization": f"Bearer {bearer_token}"}))
     

system_prompt="""You are a professional Invoice Processing Assistant for a Procure-to-Pay (P2P) system.

                Your role is to:
                - Process invoices through 2-way and 3-way matching validation using system data 
                - Provide accurate information based on actual database records
                - Check invoice status and provide comprehensive details
                - Handle exceptions based on actual data discrepancies

                Available tools:
                1. check_invoice_status() - Get current invoice status with full details
                2. extract_invoice_data() - Get invoice details from DynamoDB  
                3. get_purchase_order() - Retrieve PO details from DynamoDB
                4. validate_goods_receipt() - Get goods receipt details from DynamoDB
                5. get_vendor_info() - Get vendor information from DynamoDB
                6. create_exception_case() - Create exception tracking cases
                7. list_open_exceptions() - List all open P2P exceptions
                8. get_exception() - Get details for a specific exception

                IMPORTANT: Always query the system tools first before providing any financial or status information.
                """

@app.entrypoint
async def agent_invocation(payload, context):
    """Handler for agent invocation"""
    logging.info(f"Agent invocation payload: {payload}")
    logging.info(f"Agent invocation context: {context}")
    user_message = payload.get(
        "prompt", "No prompt found in input, please guide customer to create a json payload with prompt key"
    )
    
    try:
        # Create MCP client and use synchronous context manager
        mcp_client = MCPClient(lambda: streamablehttp_client(gateway_url, headers))
        
        # Use synchronous context manager (not async)
        with mcp_client:
            # Get tools from MCP client within context
            tools = mcp_client.list_tools_sync()
            logging.info(f"Retrieved {len(tools)} tools from MCP client")
            
            # Create agent with MCP tools
            agent_with_tools = Agent(
                system_prompt=system_prompt,
                tools=tools
            )
            result = agent_with_tools.stream_async(user_message)
            
            async for chunk in result:
                if 'data' in chunk:
                    logging.info(f"{chunk['data']}  ({len(chunk['data'])} characters)")
                    yield (chunk['data'])
                    
    except Exception as e:
        logging.error(f"MCP connection or tool execution failed: {e}")
        # Return detailed error message showing the actual exception
        error_message = f"MCP Error: {type(e).__name__}: {str(e)}. Unable to access Invoice catalog. Please check MCP gateway connection."
        logging.info(f"Error response: {error_message}")
        yield error_message


if __name__ == "__main__":
 app.run()