$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$zooForm = New-Object System.Windows.Forms.Form
$zooForm.Text = 'Zoo MCP 연결 - API 토큰 입력'
$zooForm.ClientSize = New-Object System.Drawing.Size(680, 330)
$zooForm.StartPosition = 'CenterScreen'
$zooForm.FormBorderStyle = 'FixedDialog'
$zooForm.MaximizeBox = $false
$zooForm.MinimizeBox = $false
$zooForm.TopMost = $false

$zooLabel = New-Object System.Windows.Forms.Label
$zooLabel.Text = "1. 아래 링크로 Zoo에 로그인한 뒤, API 토큰을 만드세요.`r`n   API Tokens 영역에서 생성 버튼을 찾으면 됩니다."
$zooLabel.SetBounds(20, 20, 640, 48)
$zooForm.Controls.Add($zooLabel)

$zooTokenLink = New-Object System.Windows.Forms.LinkLabel
$zooTokenLink.Text = 'Zoo API 토큰 발급 페이지 열기'
$zooTokenLink.SetBounds(20, 75, 640, 25)
$zooTokenLink.Add_LinkClicked({ Start-Process 'https://zoo.dev/account/developer' })
$zooForm.Controls.Add($zooTokenLink)

$zooPasteLabel = New-Object System.Windows.Forms.Label
$zooPasteLabel.Text = "2. 발급된 토큰 값을 복사해서 아래 칸에 붙여넣으세요.`r`n   웹주소나 비밀번호가 아닌 API 토큰입니다. 채팅에는 보내지 마세요."
$zooPasteLabel.SetBounds(20, 115, 640, 48)
$zooForm.Controls.Add($zooPasteLabel)

$zooInput = New-Object System.Windows.Forms.TextBox
$zooInput.UseSystemPasswordChar = $true
$zooInput.SetBounds(20, 175, 640, 28)
$zooForm.Controls.Add($zooInput)

$zooStorageLabel = New-Object System.Windows.Forms.Label
$zooStorageLabel.Text = "토큰은 이 Windows 사용자만 복호화할 수 있게 로컬에 암호화 보관합니다.`r`n이 입력창은 Zoo 내장 AI를 호출하지 않습니다."
$zooStorageLabel.SetBounds(20, 215, 640, 44)
$zooForm.Controls.Add($zooStorageLabel)

$zooSaveButton = New-Object System.Windows.Forms.Button
$zooSaveButton.Text = '로컬에 저장'
$zooSaveButton.SetBounds(390, 275, 130, 32)
$zooSaveButton.DialogResult = [System.Windows.Forms.DialogResult]::OK
$zooSaveButton.Enabled = $false
$zooForm.Controls.Add($zooSaveButton)
$zooForm.AcceptButton = $zooSaveButton
$zooInput.Add_TextChanged({ $zooSaveButton.Enabled = -not [string]::IsNullOrWhiteSpace($zooInput.Text) })

$zooCancelButton = New-Object System.Windows.Forms.Button
$zooCancelButton.Text = '나중에'
$zooCancelButton.SetBounds(530, 275, 130, 32)
$zooCancelButton.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
$zooForm.Controls.Add($zooCancelButton)
$zooForm.CancelButton = $zooCancelButton

$zooForm.Add_Shown({ $zooInput.Focus() })
$zooResult = $zooForm.ShowDialog()
if ($zooResult -ne [System.Windows.Forms.DialogResult]::OK) {
    $zooInput.Clear()
    $zooForm.Dispose()
    exit 0
}
if ([string]::IsNullOrWhiteSpace($zooInput.Text)) {
    $zooForm.Dispose()
    [System.Windows.Forms.MessageBox]::Show('토큰이 비어 있어 저장하지 않았습니다. 토큰 발급 후 다시 실행해 주세요.', 'Zoo MCP') | Out-Null
    exit 1
}

$zooSecure = ConvertTo-SecureString -String $zooInput.Text.Trim() -AsPlainText -Force
$zooInput.Clear()
$zooForm.Dispose()
$zooSecretDir = Join-Path $env:LOCALAPPDATA 'CES2026\ZooMcp'
[System.IO.Directory]::CreateDirectory($zooSecretDir) | Out-Null
$zooEncrypted = ConvertFrom-SecureString -SecureString $zooSecure
[System.IO.File]::WriteAllText((Join-Path $zooSecretDir 'token.dpapi'), $zooEncrypted, [System.Text.Encoding]::ASCII)
$zooSecure.Dispose()
$zooEncrypted = $null
[System.Windows.Forms.MessageBox]::Show('로컬에 암호화 저장했습니다. 채팅에 토큰 값 대신 저장 완료라고 알려주세요.', 'Zoo MCP') | Out-Null
