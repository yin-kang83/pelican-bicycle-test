# -*- coding: utf-8 -*-
"""鹈鹕测试 v7 一键复现（Windows PowerShell 5+/7）。

运行：在仓库根目录执行  .\reproduce.ps1
可用 $env:PYTHON 指定 Python 解释器；可用 $env:EDGE_PATH 指定 Edge 可执行文件。
产物：静态 SVG/PNG、24 帧 GIF/MP4、SMIL、60 秒 MP4、视差层校验报告、
      论文插图与 DOCX/PDF。
"""
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

# 1) Python
$py = $env:PYTHON
if (-not $py) {
    $candidates = @(
        (Get-Command python -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
        (Get-Command python3 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
        'C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
    )
    foreach ($c in $candidates) {
        if ($c -and (Test-Path $c)) { $py = $c; break }
    }
}
if (-not $py) {
    throw '未找到 Python：请安装 Python 3.12，或设置 $env:PYTHON 指向解释器。'
}
Write-Host "Python: $py"

# 2) 依赖
& $py -c "import PIL, numpy, imageio_ffmpeg, docx, pypdf" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host '缺少依赖，尝试安装 requirements.txt ...'
    & $py -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw '依赖安装失败，请手动 pip install -r requirements.txt' }
}

# 3) Edge（SVG → PNG 渲染）
$edge = $env:EDGE_PATH
if (-not $edge) {
    $edgeCandidates = @(
        'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        'C:\Program Files\Microsoft\Edge\Application\msedge.exe'
    )
    foreach ($c in $edgeCandidates) {
        if (Test-Path $c) { $edge = $c; break }
    }
}
if (-not $edge -or -not (Test-Path $edge)) {
    throw '未找到 Microsoft Edge：请安装 Edge，或设置 $env:EDGE_PATH。'
}
Write-Host "Edge: $edge"

function Run-Step($n, $name, $script) {
    Write-Host "[$n/7] $name ..."
    & $py $script
    if ($LASTEXITCODE -ne 0) { throw "步骤失败: $script" }
}

Run-Step 1 '静态 SVG/PNG + 像素差报告' 'scripts/build_v7.py'
Run-Step 2 '24 帧 GIF/MP4 + 运动学校验' 'scripts/build_v7_anim.py'
Run-Step 3 'SMIL 动画' 'scripts/build_v7_smil.py'
Run-Step 4 '60 秒 MP4（96 帧 ×15 + 太阳 overlay）' 'scripts/build_v7_60s.py'
Run-Step 5 '视差分层/参考系实测' 'scripts/verify_layers.py'
Run-Step 6 '论文插图' 'scripts/make_paper_figs.py'
Run-Step 7 '论文 DOCX/PDF' 'scripts/make_paper_outputs.py'

Write-Host ''
Write-Host '完成。校验值见 迭代/自审/v7/anim_check.txt、v7_60s_check.txt、v7_parallax_check.txt 与 README §4。'
