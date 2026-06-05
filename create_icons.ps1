Add-Type -AssemblyName System.Drawing
foreach ($size in 192,512) {
    $bmp = New-Object System.Drawing.Bitmap $size, $size
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::FromArgb(20,142,247))
    $brush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
    $font = New-Object System.Drawing.Font('Tahoma', 72, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $text = 'R'
    $sizeF = $g.MeasureString($text, $font)
    $g.DrawString($text, $font, $brush, ($size - $sizeF.Width)/2, ($size - $sizeF.Height)/2)
    $g.Dispose()
    $bmp.Save("icon-$size.png", [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}
