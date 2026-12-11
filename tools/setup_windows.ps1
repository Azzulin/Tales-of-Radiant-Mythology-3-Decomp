<#
Prepara o lado Windows da decomp numa máquina nova: JDK 25, Ghidra 12.2 e a extensão ghidra-allegrex v21.6,
portáteis (nada instalado no sistema), nas versões e com os SHA-256 que o projeto usa.

Uso (PowerShell, a partir de rm3-decomp\):
    powershell -ExecutionPolicy Bypass -File tools\setup_windows.ps1 [-Destino D:\Decomp\toolchain]

-Destino: pasta do toolchain (padrão: "toolchain" ao lado da pasta que contém o repositório, como na
máquina do mantenedor: D:\Decomp\toolchain). Os zips ficam em <Destino>\_downloads; um zip que já está
lá com o SHA-256 certo não é baixado de novo. Rodar de novo não refaz o que já está pronto.

O Ghidra serve à engenharia reversa (nomear e entender funções). O build do EBOOT (decomp\) roda no WSL
e não precisa dele: tools/setup_wsl.sh.
#>
param(
    [string]$Destino = (Join-Path (Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent) 'toolchain')
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$itens = @(
    @{ Nome = 'jdk25.zip'; Pasta = 'jdk-25.0.5.1+2'
       Url = 'https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jdk_x64_windows_hotspot_25.0.5.1_2.zip'
       Sha = '849d380ab0a64d9098e7d3a2de28beb73841c3b255c8284f019ccd8748c5eb5b' },
    @{ Nome = 'ghidra_12.2.zip'; Pasta = 'ghidra_12.2_PUBLIC'
       Url = 'https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.2_build/ghidra_12.2_PUBLIC_20261016.zip'
       Sha = '2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67' },
    @{ Nome = 'allegrex.zip'; Pasta = 'ghidra_12.2_PUBLIC\Ghidra\Extensions\ghidra-allegrex'
       Url = 'https://github.com/kotcrab/ghidra-allegrex/releases/download/v21.6/ghidra_12.2_PUBLIC_20261031_ghidra-allegrex.zip'
       Sha = '926e3fce9e64e213c9aab0d4f1c91dfd0872609ace5419c996e6d031e587e13a' }
)

$downloads = Join-Path $Destino '_downloads'
New-Item -ItemType Directory -Force -Path $downloads | Out-Null
Write-Host "== toolchain em $Destino"

foreach ($i in $itens) {
    $zip = Join-Path $downloads $i.Nome
    if (-not ((Test-Path $zip) -and ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLower() -eq $i.Sha))) {
        Write-Host "baixando $($i.Nome)"
        Invoke-WebRequest -Uri $i.Url -OutFile "$zip.part" -UseBasicParsing
        $h = (Get-FileHash "$zip.part" -Algorithm SHA256).Hash.ToLower()
        if ($h -ne $i.Sha) { Remove-Item "$zip.part"; throw "SHA-256 errado em $($i.Nome): $h (esperado $($i.Sha))" }
        Move-Item -Force "$zip.part" $zip
    } else { Write-Host "ok   $($i.Nome)" }
}

# extração (tar.exe vem no Windows 10 e 11 e é bem mais rápido que Expand-Archive)
foreach ($i in $itens[0..1]) {
    if (-not (Test-Path (Join-Path $Destino $i.Pasta))) {
        Write-Host "extraindo $($i.Nome)"
        tar -xf (Join-Path $downloads $i.Nome) -C $Destino
        if ($LASTEXITCODE -ne 0) { throw "falha ao extrair $($i.Nome)" }
    }
}
$ext = Join-Path $Destino 'ghidra_12.2_PUBLIC\Ghidra\Extensions'
if (-not (Test-Path (Join-Path $Destino $itens[2].Pasta))) {
    Write-Host 'instalando ghidra-allegrex'
    tar -xf (Join-Path $downloads 'allegrex.zip') -C $ext
    if ($LASTEXITCODE -ne 0) { throw 'falha ao extrair allegrex.zip' }
}

# o Ghidra usa o JDK portátil
$props = Join-Path $Destino 'ghidra_12.2_PUBLIC\support\launch.properties'
$jdk = (Join-Path $Destino 'jdk-25.0.5.1+2') -replace '\\', '/'
$linhas = Get-Content $props
$linhas = $linhas | ForEach-Object { if ($_ -match '^JAVA_HOME_OVERRIDE=') { "JAVA_HOME_OVERRIDE=$jdk" } else { $_ } }
Set-Content -Path $props -Value $linhas -Encoding ascii
Write-Host "ok   launch.properties: JAVA_HOME_OVERRIDE=$jdk"

$java = Join-Path $Destino 'jdk-25.0.5.1+2\bin\java.exe'
$versao = cmd /c "`"$java`" -version 2>&1" | Select-Object -First 1   # java -version escreve na saida de erro
Write-Host "ok   $versao"
Write-Host "GHIDRA PRONTO: $Destino\ghidra_12.2_PUBLIC\ghidraRun.bat (headless: support\analyzeHeadless.bat)"
