"""
Custom logging handlers for multi-agent parallel execution
Based on Strands Agents best practices for callback handlers
"""

import threading
import time
from datetime import datetime
from typing import Dict, Any


class MultiAgentCallbackHandler:
    """
    Custom callback handler for multi-agent systems with parallel execution.
    Provides clean, organized output with agent identification and thread safety.
    """
    
    def __init__(self, agent_name: str, show_detailed_events: bool = False):
        self.agent_name = agent_name
        self.show_detailed_events = show_detailed_events
        self.thread_id = threading.get_ident()
        self.start_time = time.time()
        self._lock = threading.Lock()
        
    def __call__(self, **kwargs):
        """Main callback handler function"""
        with self._lock:
            self._process_event(**kwargs)
    
    def _process_event(self, **kwargs):
        """Process individual events with proper formatting"""
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        prefix = f"[{timestamp}] {self.agent_name}"
        
        # Handle different event types
        if kwargs.get("init_event_loop", False):
            print(f"{prefix} 🔄 Initializing...")
            
        elif kwargs.get("start_event_loop", False):
            print(f"{prefix} ▶️  Starting processing...")
            
        elif "current_tool_use" in kwargs and kwargs["current_tool_use"].get("name"):
            tool_name = kwargs["current_tool_use"]["name"]
            # Add more descriptive tool names
            tool_descriptions = {
                "avm_simulator": "🏠 Property valuation simulation",
                "lmi_calculator": "🛡️ LMI premium calculation",
                "valuer_agent_tool": "🏠 Calling valuer specialist",
                "lmi_agent_tool": "🛡️ Calling LMI specialist",
                "extract_financial_data": "📊 Extracting financial metrics",
                "lvr_calculator": "📈 Calculating LVR",
                "dti_calculator": "💰 Calculating DTI",
                "serviceability_calculator": "💳 Calculating serviceability",
                "risk_profiler": "⚠️ Assessing risk profile"
            }
            description = tool_descriptions.get(tool_name, f"🔧 Using {tool_name}")
            print(f"{prefix} {description}")
            
        elif "message" in kwargs and kwargs["message"].get("role") == "assistant":
            # Complete message generated
            if not self.show_detailed_events:
                print(f"{prefix} ✅ Processing completed")
                
        elif kwargs.get("complete", False):
            elapsed = time.time() - self.start_time
            print(f"{prefix} ✅ Completed in {elapsed:.2f}s")
            
        elif kwargs.get("force_stop", False):
            reason = kwargs.get("force_stop_reason", "unknown")
            print(f"{prefix} 🛑 Stopped: {reason}")
            
        elif "data" in kwargs and self.show_detailed_events:
            # Only show text chunks if detailed events are enabled
            data_snippet = kwargs["data"][:50] + ("..." if len(kwargs["data"]) > 50 else "")
            print(f"{prefix} 📟 {data_snippet}")


class SilentCallbackHandler:
    """
    Silent callback handler that suppresses all output.
    Used for agents that should run quietly in parallel.
    """
    
    def __call__(self, **kwargs):
        # Suppress all output
        pass


class CoordinatorCallbackHandler:
    """
    Special callback handler for the coordinator agent.
    Shows high-level orchestration events only.
    """
    
    def __init__(self):
        self.agent_name = "COORDINATOR"
        self._lock = threading.Lock()
        
    def __call__(self, **kwargs):
        with self._lock:
            self._process_event(**kwargs)
    
    def _process_event(self, **kwargs):
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        prefix = f"[{timestamp}] {self.agent_name}"
        
        # Only show major orchestration events
        if kwargs.get("init_event_loop", False):
            print(f"{prefix} 🎯 Starting mortgage assessment workflow...")
            
        elif "current_tool_use" in kwargs and kwargs["current_tool_use"].get("name"):
            tool_name = kwargs["current_tool_use"]["name"]
            # Map tool names to friendly descriptions
            tool_descriptions = {
                "validation_agent_tool": "📋 Validating application",
                "credit_risk_agent_tool": "📊 Assessing credit risk", 
                "external_services_agent_tool": "🏢 Coordinating external services",
                "decisioning_agent_tool": "⚖️  Making final decision"
            }
            description = tool_descriptions.get(tool_name, f"🔧 Using {tool_name}")
            print(f"{prefix} {description}")
            
        elif kwargs.get("complete", False):
            print(f"{prefix} ✅ Workflow completed successfully")


def create_agent_handler(agent_name: str, handler_type: str = "standard") -> Any:
    """
    Factory function to create appropriate callback handlers for different agents.
    
    Args:
        agent_name: Name of the agent for logging identification
        handler_type: Type of handler ("standard", "silent", "coordinator", "detailed")
        
    Returns:
        Appropriate callback handler instance
    """
    if handler_type == "silent":
        return SilentCallbackHandler()
    elif handler_type == "coordinator":
        return CoordinatorCallbackHandler()
    elif handler_type == "detailed":
        return MultiAgentCallbackHandler(agent_name, show_detailed_events=True)
    else:
        return MultiAgentCallbackHandler(agent_name, show_detailed_events=False)


# Utility function for clean parallel execution logging
def log_parallel_start(operation_name: str, agents: list):
    """Log the start of parallel agent execution"""
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    agent_list = ", ".join(agents)
    print(f"[{timestamp}] 🚀 PARALLEL: Starting {operation_name} with agents: {agent_list}")


def log_parallel_complete(operation_name: str, elapsed_time: float):
    """Log the completion of parallel agent execution"""
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"[{timestamp}] ✅ PARALLEL: {operation_name} completed in {elapsed_time:.2f}s")