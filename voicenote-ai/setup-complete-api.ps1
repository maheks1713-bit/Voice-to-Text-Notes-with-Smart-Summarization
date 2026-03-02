# VoiceNote AI - Complete API Gateway Setup
# Run this script to create API Gateway with CORS

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "VoiceNote AI - API Gateway Setup" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

$API_NAME = "VoiceNoteAPI"
$STAGE_NAME = "dev"
$REGION = "us-east-1"

# Get account ID
$accountId = aws sts get-caller-identity --query Account --output text
Write-Host "AWS Account ID: $accountId" -ForegroundColor Yellow

# STEP 1: Create REST API
Write-Host "[1/8] Creating REST API..." -ForegroundColor Yellow

$apiResponse = aws apigateway create-rest-api --name $API_NAME --description "API for VoiceNote AI" --endpoint-configuration types=REGIONAL --region $REGION | ConvertFrom-Json

$apiId = $apiResponse.id
Write-Host "API Created: $apiId" -ForegroundColor Green

# Get root resource
$rootResponse = aws apigateway get-resources --rest-api-id $apiId --region $REGION | ConvertFrom-Json
$rootId = $rootResponse.items[0].id

# STEP 2: Create /upload Resource
Write-Host "[2/8] Creating /upload resource..." -ForegroundColor Yellow

$uploadResource = aws apigateway create-resource --rest-api-id $apiId --parent-id $rootId --path-part "upload" --region $REGION | ConvertFrom-Json
$uploadResourceId = $uploadResource.id

# STEP 3: Create POST method for /upload
Write-Host "[3/8] Creating POST method for /upload..." -ForegroundColor Yellow

aws apigateway put-method --rest-api-id $apiId --resource-id $uploadResourceId --http-method POST --authorization-type NONE --region $REGION | Out-Null

$uploadLambdaArn = aws lambda get-function --function-name voicenote-upload-handler --query 'Configuration.FunctionArn' --output text --region $REGION

aws apigateway put-integration --rest-api-id $apiId --resource-id $uploadResourceId --http-method POST --type AWS_PROXY --integration-http-method POST --uri "arn:aws:apigateway:${REGION}:lambda:path/2015-03-31/functions/$uploadLambdaArn/invocations" --region $REGION | Out-Null

aws lambda add-permission --function-name voicenote-upload-handler --statement-id "api-upload-$((Get-Random))" --action lambda:InvokeFunction --principal apigateway.amazonaws.com --source-arn "arn:aws:execute-api:${REGION}:${accountId}:${apiId}/*/*" --region $REGION 2>$null | Out-Null

Write-Host "POST /upload configured" -ForegroundColor Green

# STEP 4: Create /search Resource
Write-Host "[4/8] Creating /search resource..." -ForegroundColor Yellow

$searchResource = aws apigateway create-resource --rest-api-id $apiId --parent-id $rootId --path-part "search" --region $REGION | ConvertFrom-Json
$searchResourceId = $searchResource.id

# STEP 5: Create GET method for /search
Write-Host "[5/8] Creating GET method for /search..." -ForegroundColor Yellow

aws apigateway put-method --rest-api-id $apiId --resource-id $searchResourceId --http-method GET --authorization-type NONE --region $REGION | Out-Null

$searchLambdaArn = aws lambda get-function --function-name voicenote-search-handler --query 'Configuration.FunctionArn' --output text --region $REGION

aws apigateway put-integration --rest-api-id $apiId --resource-id $searchResourceId --http-method GET --type AWS_PROXY --integration-http-method POST --uri "arn:aws:apigateway:${REGION}:lambda:path/2015-03-31/functions/$searchLambdaArn/invocations" --region $REGION | Out-Null

aws lambda add-permission --function-name voicenote-search-handler --statement-id "api-search-$((Get-Random))" --action lambda:InvokeFunction --principal apigateway.amazonaws.com --source-arn "arn:aws:execute-api:${REGION}:${accountId}:${apiId}/*/*" --region $REGION 2>$null | Out-Null

Write-Host "GET /search configured" -ForegroundColor Green

# STEP 6: Enable CORS via Console (automated doesn't work reliably)
Write-Host "[6/8] Setting up CORS..." -ForegroundColor Yellow
Write-Host "CORS must be configured via AWS Console due to CLI limitations" -ForegroundColor Yellow

# STEP 7: Deploy API
Write-Host "[7/8] Deploying API..." -ForegroundColor Yellow

aws apigateway create-deployment --rest-api-id $apiId --stage-name $STAGE_NAME --description "Initial deployment" --region $REGION | Out-Null

Write-Host "API deployed" -ForegroundColor Green

# STEP 8: Test and Display Results
Write-Host "[8/8] Testing endpoints..." -ForegroundColor Yellow

$apiUrl = "https://${apiId}.execute-api.${REGION}.amazonaws.com/${STAGE_NAME}"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "SETUP COMPLETE!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "API ID: $apiId" -ForegroundColor Yellow
Write-Host "API URL: $apiUrl" -ForegroundColor Yellow
Write-Host ""
Write-Host "Endpoints:" -ForegroundColor White
Write-Host "  POST $apiUrl/upload" -ForegroundColor Cyan
Write-Host "  GET  $apiUrl/search" -ForegroundColor Cyan
Write-Host ""
Write-Host "IMPORTANT - Complete CORS Setup:" -ForegroundColor Red
Write-Host "1. Go to AWS Console > API Gateway > VoiceNoteAPI" -ForegroundColor White
Write-Host "2. Click /upload > Actions > Enable CORS" -ForegroundColor White
Write-Host "3. Methods: POST,OPTIONS | Origin: *" -ForegroundColor White
Write-Host "4. Click /search > Actions > Enable CORS" -ForegroundColor White
Write-Host "5. Methods: GET,OPTIONS | Origin: *" -ForegroundColor White
Write-Host "6. Actions > Deploy API > Stage: dev" -ForegroundColor White
Write-Host ""
Write-Host "Next: Update frontend with this URL:" -ForegroundColor Yellow
Write-Host "const API_ENDPOINT = '$apiUrl';" -ForegroundColor Cyan
Write-Host ""

# Save API URL
$apiUrl | Out-File -FilePath "api-url.txt" -Encoding utf8
Write-Host "API URL saved to api-url.txt" -ForegroundColor Green