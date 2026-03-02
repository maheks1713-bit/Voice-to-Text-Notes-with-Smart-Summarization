import boto3
import json
from boto3.dynamodb.conditions import Key, Attr

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('VoiceNotes')

def lambda_handler(event, context):
    try:
        # Get query parameters
        params = event.get('queryStringParameters', {}) or {}
        user_id = params.get('userId', 'test-user')
        keyword = params.get('q', '')
        start_date = params.get('startDate')
        end_date = params.get('endDate')
        
        # Build query
        query_kwargs = {
            'KeyConditionExpression': Key('userId').eq(user_id)
        }
        
        # Add date range filter
        if start_date and end_date:
            query_kwargs['KeyConditionExpression'] &= Key('noteId').between(start_date, end_date)
        
        # Add keyword filter
        filter_expressions = []
        if keyword:
            filter_expressions.append(Attr('summary').contains(keyword))
            filter_expressions.append(Attr('fullText').contains(keyword))
            filter_expressions.append(Attr('keyPhrases').contains(keyword))
            
            # Combine with OR
            combined_filter = filter_expressions[0]
            for expr in filter_expressions[1:]:
                combined_filter = combined_filter | expr
            
            query_kwargs['FilterExpression'] = combined_filter
        
        # Execute query
        response = table.query(**query_kwargs)
        
        # Format results
        notes = response.get('Items', [])
        
        return {
            'statusCode': 200,
            'headers': {
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type',
                'Access-Control-Allow-Methods': 'GET, OPTIONS'
            },
            'body': json.dumps({
                'notes': notes,
                'count': len(notes)
            }, default=str)
        }
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {'Access-Control-Allow-Origin': '*'},
            'body': json.dumps({'error': str(e)})
        }