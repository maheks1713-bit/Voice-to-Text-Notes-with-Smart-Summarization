import boto3
import json
import time
import os
from urllib.parse import unquote_plus

s3_client = boto3.client('s3')
transcribe = boto3.client('transcribe')
bedrock = boto3.client('bedrock-runtime')
comprehend = boto3.client('comprehend')
dynamodb = boto3.resource('dynamodb')

TRANSCRIPT_BUCKET = os.environ.get('TRANSCRIPT_BUCKET', 'voicenote-transcripts-abc')
TABLE_NAME = os.environ.get('DYNAMODB_TABLE', 'VoiceNotes')

def lambda_handler(event, context):
    try:
        # Get S3 event details
        record = event['Records'][0]
        bucket = record['s3']['bucket']['name']
        key = unquote_plus(record['s3']['object']['key'])
        
        print(f"Processing file: s3://{bucket}/{key}")
        
        # Parse userId and noteId from key (format: userId/noteId-uuid.ext)
        parts = key.split('/')
        user_id = parts[0]
        note_id = parts[1].split('-')[0]
        
        # Update status to PROCESSING
        table = dynamodb.Table(TABLE_NAME)
        table.update_item(
            Key={'userId': user_id, 'noteId': note_id},
            UpdateExpression='SET #status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': 'PROCESSING'}
        )
        
        # Start transcription job
        job_name = f"transcribe-{note_id}-{int(time.time())}"
        file_format = key.split('.')[-1].lower()
        
        # Map file extensions to Transcribe formats
        format_map = {
            'mp3': 'mp3',
            'mp4': 'mp4',
            'wav': 'wav',
            'm4a': 'mp4',
            'flac': 'flac'
        }
        
        transcribe.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={'MediaFileUri': f's3://{bucket}/{key}'},
            MediaFormat=format_map.get(file_format, 'mp3'),
            LanguageCode='en-US',
            OutputBucketName=TRANSCRIPT_BUCKET,
            OutputKey=f'{user_id}/{note_id}-transcript.json'
        )
        
        print(f"Started transcription job: {job_name}")
        
        # Poll for completion (in production, use Step Functions)
        max_attempts = 60  # 10 minutes max
        attempt = 0
        
        while attempt < max_attempts:
            attempt += 1
            time.sleep(10)
            
            response = transcribe.get_transcription_job(
                TranscriptionJobName=job_name
            )
            
            status = response['TranscriptionJob']['TranscriptionJobStatus']
            print(f"Attempt {attempt}: Status = {status}")
            
            if status == 'COMPLETED':
                transcript_uri = response['TranscriptionJob']['Transcript']['TranscriptFileUri']
                process_completed_transcript(user_id, note_id, transcript_uri, table)
                break
                
            elif status == 'FAILED':
                print(f"Transcription failed: {response}")
                table.update_item(
                    Key={'userId': user_id, 'noteId': note_id},
                    UpdateExpression='SET #status = :status',
                    ExpressionAttributeNames={'#status': 'status'},
                    ExpressionAttributeValues={':status': 'FAILED'}
                )
                break
        
        return {'statusCode': 200, 'body': 'Processing complete'}
        
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {'statusCode': 500, 'body': str(e)}

def process_completed_transcript(user_id, note_id, transcript_uri, table):
    try:
        # Extract bucket and key from URI
        # Format: https://s3.region.amazonaws.com/bucket/key
        uri_parts = transcript_uri.replace('https://', '').split('/')
        transcript_bucket = uri_parts[0].split('.')[0]
        transcript_key = '/'.join(uri_parts[1:])
        
        # Download transcript
        response = s3_client.get_object(Bucket=TRANSCRIPT_BUCKET, Key=f'{user_id}/{note_id}-transcript.json')
        transcript_data = json.loads(response['Body'].read())
        
        # Extract full text
        full_text = transcript_data['results']['transcripts'][0]['transcript']
        print(f"Transcript length: {len(full_text)} characters")
        
        # Generate summary using Bedrock
        summary = generate_summary(full_text)
        
        # Extract action items
        action_items = extract_action_items(full_text)
        
        # Extract key phrases using Comprehend
        key_phrases = extract_key_phrases(full_text)
        
        # Update DynamoDB
        table.update_item(
            Key={'userId': user_id, 'noteId': note_id},
            UpdateExpression='''
                SET #status = :status,
                    summary = :summary,
                    actionItems = :actions,
                    keyPhrases = :phrases,
                    transcriptS3Key = :transcript,
                    fullText = :text,
                    updatedAt = :updated
            ''',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={
                ':status': 'COMPLETED',
                ':summary': summary,
                ':actions': action_items,
                ':phrases': key_phrases,
                ':transcript': f'{user_id}/{note_id}-transcript.json',
                ':text': full_text[:5000],  # Store first 5000 chars for search
                ':updated': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
            }
        )
        
        print("Successfully processed transcript")
        
    except Exception as e:
        print(f"Error processing transcript: {str(e)}")
        raise

def generate_summary(text):
    try:
        # Limit text to ~4000 tokens (roughly 16000 chars)
        limited_text = text[:16000]
        
        prompt = f"""Summarize the following transcript in 2-3 concise sentences. Focus on the main topics and key points discussed.

Transcript:
{limited_text}

Summary:"""
        
        response = bedrock.invoke_model(
            modelId='anthropic.claude-3-haiku-20240307-v1:0',
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 300,
                'messages': [
                    {'role': 'user', 'content': prompt}
                ],
                'temperature': 0.3
            })
        )
        
        result = json.loads(response['body'].read())
        summary = result['content'][0]['text'].strip()
        return summary
        
    except Exception as e:
        print(f"Error generating summary: {str(e)}")
        return "Summary generation failed"

def extract_action_items(text):
    try:
        limited_text = text[:16000]
        
        prompt = f"""Extract action items from this transcript. Return ONLY a JSON array of strings, with no additional text or formatting.

Transcript:
{limited_text}

Return format example: ["Action 1", "Action 2", "Action 3"]

If no action items found, return: []"""
        
        response = bedrock.invoke_model(
            modelId='anthropic.claude-3-haiku-20240307-v1:0',
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 500,
                'messages': [
                    {'role': 'user', 'content': prompt}
                ],
                'temperature': 0.3
            })
        )
        
        result = json.loads(response['body'].read())
        action_text = result['content'][0]['text'].strip()
        
        # Try to parse as JSON
        try:
            actions = json.loads(action_text)
            if isinstance(actions, list):
                return actions[:10]  # Limit to 10 items
        except:
            pass
        
        return []
        
    except Exception as e:
        print(f"Error extracting action items: {str(e)}")
        return []

def extract_key_phrases(text):
    try:
        # Comprehend has 5KB limit
        limited_text = text[:5000]
        
        response = comprehend.detect_key_phrases(
            Text=limited_text,
            LanguageCode='en'
        )
        
        phrases = [phrase['Text'] for phrase in response['KeyPhrases'][:15]]
        return phrases
        
    except Exception as e:
        print(f"Error extracting key phrases: {str(e)}")
        return []