# Cadastra os segredos do GitHub Actions a partir do seu .env LOCAL, sem mostrar valores.
# Voce executa; os valores vao direto do .env para o GitHub (gh secret set), nunca para o chat.
$repo = "luudelfino91-lgtm/radar-legislativo-bussola-publica"
$envFile = Join-Path (Split-Path $PSScriptRoot -Parent) ".env"
foreach ($name in @("DATABASE_URL", "OPENAI_API_KEY")) {
    $line = Get-Content $envFile | Where-Object { $_ -match "^$name=" } | Select-Object -First 1
    if (-not $line) { Write-Host "$name nao encontrado no .env"; continue }
    $value = $line.Substring($name.Length + 1)
    if (-not $value) { Write-Host "$name esta vazio no .env"; continue }
    $value | gh secret set $name --repo $repo
    Write-Host "segredo $name cadastrado"
}
