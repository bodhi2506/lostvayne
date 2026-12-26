# Windows' own text recognition: one picture per line on the way in (base64), one line of text on the way out. Nothing is written to the disk.
# Used by screen_text.py.
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]; $null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]; $null=[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Foundation,ContentType=WindowsRuntime]
$as=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Await($op,$t){ $k=$as.MakeGenericMethod($t).Invoke($null,@($op)); $k.Wait(); $k.Result }
$e=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages(); if(-not $e){$e=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))}
[Console]::OutputEncoding=[Text.Encoding]::UTF8; [Console]::WriteLine('ready')
while($l=[Console]::In.ReadLine()){ $b=[Convert]::FromBase64String($l); $m=[IO.MemoryStream]::new($b); $s=[System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($m)
 $d=Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder]); $i=Await ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap]); $r=Await ($e.RecognizeAsync($i)) ([Windows.Media.Ocr.OcrResult])
 [Console]::WriteLine((($r.Lines|%{$_.Text}) -join [char]31)); $m.Dispose() }
