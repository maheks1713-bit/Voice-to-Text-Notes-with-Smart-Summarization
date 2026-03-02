import boto3
import json
import uuid
from datetime import datetime

s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('VoiceNotes')

def lambda_handler(event, context):
    try:
        # Parse request body
        body = json.loads(event['body'])
        user_id = body.get('userId', 'test-user')
        file_name = body['fileName']
        content_type = body.get('contentType', 'audio/mpeg')
        
        # Generate unique note ID
        note_id = datetime.utcnow().isoformat() + 'Z'
        file_extension = file_name.split('.')[-1]
        s3_key = f"{user_id}/{note_id}-{uuid.uuid4()}.{file_extension}"
        
        # Generate presigned URL (15 min expiration)
        upload_url = s3_client.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': 'voicenote-uploads-abc',  # REPLACE WITH YOUR BUCKET
                'Key': s3_key,
                'ContentType': content_type
            },
            ExpiresIn=900
        )
        
        # Create DynamoDB entry
        table.put_item(Item={
            'userId': user_id,
            'noteId': note_id,
            'audioS3Key': s3_key,
            'status': 'UPLOADING',
            'createdAt': note_id,
            'updatedAt': note_id,
            'fileName': file_name
        })
        
        return {
            'statusCode': 200,
            'headers': {
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type',
                'Access-Control-Allow-Methods': 'POST, OPTIONS'
            },
            'body': json.dumps({
                'uploadUrl': upload_url,
                'noteId': note_id,
                's3Key': s3_key
            })
        }
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {'Access-Control-Allow-Origin': '*'},
            'body': json.dumps({'error': str(e)})
        }