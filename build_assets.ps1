Add-Type -AssemblyName System.Drawing

$srcPath = 'C:\Users\admin\.gemini\antigravity\brain\9f17d4fd-00d7-44bd-86e4-4f65eb89e8ae\.user_uploaded\media_1796894126493_426bb871.jpg'
$outDir = Join-Path $PSScriptRoot 'assets'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$orig = [System.Drawing.Bitmap]::new($srcPath)
$cropH = [int]($orig.Height * 0.79)
$cropW = $orig.Width
$cropped = [System.Drawing.Bitmap]::new($cropW, $cropH, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($cropped)
$g.DrawImage(
    $orig,
    [System.Drawing.Rectangle]::new(0, 0, $cropW, $cropH),
    [System.Drawing.Rectangle]::new(0, 0, $cropW, $cropH),
    [System.Drawing.GraphicsUnit]::Pixel
)
$g.Dispose()
$orig.Dispose()

# Flood-fill outer light background to transparent
$visited = [bool[]]::new($cropW * $cropH)
$q = [System.Collections.Generic.Queue[int]]::new()
$seeds = @(@(0, 0), @(($cropW - 1), 0), @(0, ($cropH - 1)), @(($cropW - 1), ($cropH - 1)))
foreach ($pt in $seeds) {
    $idx = $pt[1] * $cropW + $pt[0]
    if (-not $visited[$idx]) {
        $visited[$idx] = $true
        $q.Enqueue($idx)
    }
}

while ($q.Count -gt 0) {
    $idx = $q.Dequeue()
    $x = $idx % $cropW
    $y = [int][Math]::Floor($idx / $cropW)
    $c = $cropped.GetPixel($x, $y)
    if ($c.R -ge 225 -and $c.G -ge 225 -and $c.B -ge 225) {
        $cropped.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(0, 0, 0, 0))
        if ($x -gt 0) { $n = $idx - 1; if (-not $visited[$n]) { $visited[$n] = $true; $q.Enqueue($n) } }
        if ($x -lt ($cropW - 1)) { $n = $idx + 1; if (-not $visited[$n]) { $visited[$n] = $true; $q.Enqueue($n) } }
        if ($y -gt 0) { $n = $idx - $cropW; if (-not $visited[$n]) { $visited[$n] = $true; $q.Enqueue($n) } }
        if ($y -lt ($cropH - 1)) { $n = $idx + $cropW; if (-not $visited[$n]) { $visited[$n] = $true; $q.Enqueue($n) } }
    }
}

# 1. Idle flip frames (fish_0..7.png)
$size = 116
$scales = @(1.0, 0.72, 0.38, 0.14, -0.14, -0.38, -0.72, -1.0)
for ($i = 0; $i -lt $scales.Count; $i++) {
    $s = $scales[$i]
    $frame = [System.Drawing.Bitmap]::new($size, $size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $fg = [System.Drawing.Graphics]::FromImage($frame)
    $fg.Clear([System.Drawing.Color]::Transparent)
    $fg.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $w = [Math]::Max(2, [int]([Math]::Round($size * [Math]::Abs($s))))
    $x = [int](($size - $w) / 2)
    if ($s -lt 0) {
        $flipped = $cropped.Clone()
        $flipped.RotateFlip([System.Drawing.RotateFlipType]::RotateNoneFlipX)
        $fg.DrawImage($flipped, $x, 0, $w, $size)
        $flipped.Dispose()
    } else {
        $fg.DrawImage($cropped, $x, 0, $w, $size)
    }
    $fg.Dispose()
    $frame.Save((Join-Path $outDir ('fish_' + $i + '.png')), [System.Drawing.Imaging.ImageFormat]::Png)
    $frame.Dispose()
}

$cropped.Dispose()

# Helper to draw cartoon salted-fish character for stand / salt / sprint states
function New-FishPose {
    param(
        [string]$OutPath,
        [string]$Pose,      # 'stand0','stand1','salt0','salt1','sprint0','sprint1'
        [bool]$FlipX = $false
    )
    $bmp = [System.Drawing.Bitmap]::new($size, $size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.Clear([System.Drawing.Color]::Transparent)

    $ink = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(255, 32, 32, 36), 2.4)
    $ink.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $ink.StartCap = [System.Drawing.Drawing2D.LineCap]::Round
    $ink.EndCap = [System.Drawing.Drawing2D.LineCap]::Round

    $bodyBrush = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
        [System.Drawing.Point]::new(30, 20),
        [System.Drawing.Point]::new(85, 80),
        [System.Drawing.Color]::FromArgb(255, 130, 134, 142),
        [System.Drawing.Color]::FromArgb(255, 240, 240, 244)
    )
    $tailBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255, 150, 154, 162))
    $whiteBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::White)
    $blackBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255, 24, 24, 28))
    $noteBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255, 167, 139, 250))
    $saltBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255, 248, 250, 252))
    $saltBorder = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(255, 148, 163, 184), 1.2)
    $speedPen = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(220, 251, 191, 36), 2.2)

    $bobY = 0
    if ($Pose -eq 'stand1') { $bobY = -4 }
    if ($Pose -eq 'salt1') { $bobY = -3 }
    if ($Pose -eq 'sprint1') { $bobY = -3 }

    if ($Pose -like 'sprint*') {
        # Leaning forward sprinting salted fish
        $g.TranslateTransform(58, 56 + $bobY)
        $g.RotateTransform(24)
        $g.TranslateTransform(-58, -(56 + $bobY))

        # Tail
        $tailPts = [System.Drawing.PointF[]]@(
            [System.Drawing.PointF]::new(28, 72 + $bobY),
            [System.Drawing.PointF]::new(10, 82 + $bobY),
            [System.Drawing.PointF]::new(18, 66 + $bobY),
            [System.Drawing.PointF]::new(12, 54 + $bobY)
        )
        $g.FillPolygon($tailBrush, $tailPts)
        $g.DrawPolygon($ink, $tailPts)

        # Body
        $g.FillEllipse($bodyBrush, 24, 30 + $bobY, 64, 36)
        $g.DrawEllipse($ink, 24, 30 + $bobY, 64, 36)

        # Determined eye
        $g.FillEllipse($whiteBrush, 68, 38 + $bobY, 10, 10)
        $g.DrawEllipse($ink, 68, 38 + $bobY, 10, 10)
        $g.FillEllipse($blackBrush, 72, 41 + $bobY, 4, 4)
        $g.DrawLine($ink, 66, 35 + $bobY, 79, 39 + $bobY)

        # Open mouth shouting
        $g.FillEllipse($blackBrush, 80, 49 + $bobY, 8, 6)

        $g.ResetTransform()

        # Fast running stick legs
        if ($Pose -eq 'sprint0') {
            $g.DrawLine($ink, 52, 68, 36, 94)
            $g.DrawLine($ink, 36, 94, 44, 98)
            $g.DrawLine($ink, 62, 68, 78, 90)
            $g.DrawLine($ink, 78, 90, 86, 86)
        } else {
            $g.DrawLine($ink, 52, 68, 66, 94)
            $g.DrawLine($ink, 66, 94, 75, 96)
            $g.DrawLine($ink, 60, 68, 34, 86)
            $g.DrawLine($ink, 34, 86, 28, 80)
        }

        # Speed lines
        $g.DrawLine($speedPen, 4, 34, 22, 34)
        $g.DrawLine($speedPen, 2, 48, 18, 48)
        $g.DrawLine($speedPen, 8, 62, 24, 62)
    } else {
        # Standing upright fish (singing or throwing salt)
        # Yellow lounge chair behind at bottom
        $chairBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255, 250, 224, 100))
        $chairPts = [System.Drawing.PointF[]]@(
            [System.Drawing.PointF]::new(14, 92),
            [System.Drawing.PointF]::new(96, 82),
            [System.Drawing.PointF]::new(102, 98),
            [System.Drawing.PointF]::new(20, 108)
        )
        $g.FillPolygon($chairBrush, $chairPts)
        $g.DrawPolygon($ink, $chairPts)
        $chairBrush.Dispose()

        # Legs standing up
        $g.DrawLine($ink, 48, 74 + $bobY, 44, 96)
        $g.DrawLine($ink, 44, 96, 38, 98)
        $g.DrawLine($ink, 62, 74 + $bobY, 66, 96)
        $g.DrawLine($ink, 66, 96, 73, 98)

        # Tail fin
        $tailPts = [System.Drawing.PointF[]]@(
            [System.Drawing.PointF]::new(46, 74 + $bobY),
            [System.Drawing.PointF]::new(32, 86 + $bobY),
            [System.Drawing.PointF]::new(46, 82 + $bobY)
        )
        $g.FillPolygon($tailBrush, $tailPts)
        $g.DrawPolygon($ink, $tailPts)

        # Upright fish body
        $g.FillEllipse($bodyBrush, 38, 18 + $bobY, 36, 62)
        $g.DrawEllipse($ink, 38, 18 + $bobY, 36, 62)

        # Gill line
        $g.DrawArc($ink, 44, 34 + $bobY, 24, 16, 20, 140)

        if ($Pose -like 'stand*') {
            # Happy singing eyes + open mouth
            $g.DrawArc($ink, 46, 26 + $bobY, 8, 6, 180, 180)
            $g.DrawArc($ink, 58, 26 + $bobY, 8, 6, 180, 180)
            $g.FillEllipse($blackBrush, 52, 34 + $bobY, 9, 8)
            # Arms waving with mic/glass
            $armY = if ($Pose -eq 'stand0') { 38 } else { 30 }
            $g.DrawLine($ink, 40, 48 + $bobY, 24, $armY + $bobY)
            $g.DrawLine($ink, 72, 48 + $bobY, 88, $armY + $bobY)
            # Musical notes
            $font = [System.Drawing.Font]::new('Segoe UI', 12, [System.Drawing.FontStyle]::Bold)
            $g.DrawString('♪', $font, $noteBrush, 12, 10 + $bobY)
            $g.DrawString('♫', $font, $noteBrush, 84, 8 - $bobY)
            $font.Dispose()
        } else {
            # Angry eyes (> <) + grimace + throwing salt!
            $g.DrawLine($ink, 45, 27 + $bobY, 52, 31 + $bobY)
            $g.DrawLine($ink, 67, 27 + $bobY, 60, 31 + $bobY)
            $g.FillEllipse($blackBrush, 48, 31 + $bobY, 4, 4)
            $g.FillEllipse($blackBrush, 60, 31 + $bobY, 4, 4)
            $g.DrawArc($ink, 49, 36 + $bobY, 14, 7, 180, 180)

            # Arm flinging salt
            $flingY = if ($Pose -eq 'salt0') { 46 } else { 24 }
            $g.DrawLine($ink, 72, 48 + $bobY, 92, $flingY + $bobY)
            $g.DrawLine($ink, 40, 48 + $bobY, 26, 56 + $bobY)

            # Salt crystals flying
            $saltPts = if ($Pose -eq 'salt0') {
                @(@(90, 26), @(98, 20), @(104, 30), @(94, 34), @(106, 16))
            } else {
                @(@(84, 14), @(94, 10), @(102, 20), @(88, 22), @(106, 28))
            }
            foreach ($sp in $saltPts) {
                $g.FillRectangle($saltBrush, $sp[0], $sp[1], 5, 5)
                $g.DrawRectangle($saltBorder, $sp[0], $sp[1], 5, 5)
            }
        }
    }

    if ($FlipX) {
        $bmp.RotateFlip([System.Drawing.RotateFlipType]::RotateNoneFlipX)
    }

    $g.Dispose()
    $ink.Dispose()
    $bodyBrush.Dispose()
    $tailBrush.Dispose()
    $whiteBrush.Dispose()
    $blackBrush.Dispose()
    $noteBrush.Dispose()
    $saltBrush.Dispose()
    $saltBorder.Dispose()
    $speedPen.Dispose()

    $bmp.Save($OutPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

New-FishPose -OutPath (Join-Path $outDir 'fish_stand_0.png') -Pose 'stand0'
New-FishPose -OutPath (Join-Path $outDir 'fish_stand_1.png') -Pose 'stand1'
New-FishPose -OutPath (Join-Path $outDir 'fish_salt_0.png') -Pose 'salt0'
New-FishPose -OutPath (Join-Path $outDir 'fish_salt_1.png') -Pose 'salt1'
New-FishPose -OutPath (Join-Path $outDir 'fish_sprint_r0.png') -Pose 'sprint0' -FlipX $false
New-FishPose -OutPath (Join-Path $outDir 'fish_sprint_r1.png') -Pose 'sprint1' -FlipX $false
New-FishPose -OutPath (Join-Path $outDir 'fish_sprint_l0.png') -Pose 'sprint0' -FlipX $true
New-FishPose -OutPath (Join-Path $outDir 'fish_sprint_l1.png') -Pose 'sprint1' -FlipX $true

Write-Output 'ASSETS_OK'
