$envVars = @()
Get-Content .env | ForEach-Object {
    if ($_ -match "^(.*?)=(.*)$") {
        $key = $matches[1].Trim()
        $value = $matches[2].Trim().Trim('"').Trim("'")
        if ($key -ne "") {
            $envVars += "$key=$value"
        }
    }
}

Write-Host "Fetching ACR password..."
$password = python -m azure.cli acr credential show -n mondaybiagentacr --query "passwords[0].value" -o tsv

Write-Host "Updating Azure Container Instance in centralindia..."
python -m azure.cli container create `
    --resource-group monday-bi-rg `
    --name monday-bi-container `
    --image mondaybiagentacr.azurecr.io/mondaybiagent:latest `
    --registry-login-server mondaybiagentacr.azurecr.io `
    --registry-username mondaybiagentacr `
    --registry-password $password `
    --dns-name-label mondaybiagent `
    --ports 8000 `
    --os-type Linux `
    --ip-address Public `
    --cpu 1 `
    --memory 1.5 `
    --location centralindia `
    --environment-variables $envVars
