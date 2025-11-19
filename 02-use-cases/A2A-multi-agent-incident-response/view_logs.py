#!/usr/bin/env env python3
"""
Script to view CloudWatch logs for the host agent
"""
import boto3
import sys
from datetime import datetime, timedelta
import time

def get_log_group_name():
    """Get the log group name from CloudFormation stack"""
    try:
        with open('.a2a.config', 'r') as f:
            import yaml
            config = yaml.safe_load(f)
            stack_name = config.get('host_agent_stack_name', 'host-agent-a2a')
            
        cfn = boto3.client('cloudformation')
        response = cfn.describe_stacks(StackName=stack_name)
        
        for output in response['Stacks'][0]['Outputs']:
            if output['OutputKey'] == 'LogGroupName':
                return output['OutputValue']
                
        # Fallback: construct log group name
        return f"/aws/bedrock-agentcore/{stack_name}"
    except Exception as e:
        print(f"Error getting log group name: {e}")
        return None

def tail_logs(log_group_name, minutes=10):
    """Tail CloudWatch logs"""
    logs = boto3.client('logs')
    
    # Get log streams
    try:
        streams_response = logs.describe_log_streams(
            logGroupName=log_group_name,
            orderBy='LastEventTime',
            descending=True,
            limit=5
        )
        
        if not streams_response['logStreams']:
            print(f"No log streams found in {log_group_name}")
            return
            
        print(f"Found {len(streams_response['logStreams'])} recent log streams")
        
        # Get logs from the last N minutes
        start_time = int((datetime.now() - timedelta(minutes=minutes)).timestamp() * 1000)
        
        for stream in streams_response['logStreams']:
            stream_name = stream['logStreamName']
            print(f"\n{'='*80}")
            print(f"Log Stream: {stream_name}")
            print(f"{'='*80}\n")
            
            try:
                events_response = logs.get_log_events(
                    logGroupName=log_group_name,
                    logStreamName=stream_name,
                    startTime=start_time,
                    startFromHead=True
                )
                
                for event in events_response['events']:
                    timestamp = datetime.fromtimestamp(event['timestamp'] / 1000)
                    print(f"[{timestamp}] {event['message']}")
                    
            except Exception as e:
                print(f"Error reading stream {stream_name}: {e}")
                
    except Exception as e:
        print(f"Error accessing logs: {e}")
        print(f"Make sure the log group exists: {log_group_name}")

if __name__ == "__main__":
    minutes = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    
    log_group_name = get_log_group_name()
    if not log_group_name:
        print("Could not determine log group name")
        sys.exit(1)
        
    print(f"Viewing logs from: {log_group_name}")
    print(f"Looking back: {minutes} minutes\n")
    
    tail_logs(log_group_name, minutes)
