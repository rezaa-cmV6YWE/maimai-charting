# Patches a private copy of MajdataViewX so that it can record without the editor.
# Every fix looks for its own code pattern, so versions that no longer have a bug are left alone.
param([Parameter(Mandatory)][string]$Managed, [Parameter(Mandatory)][string]$Cecil,
      [int]$Port = 8093, [int]$VSync = 1)
$ErrorActionPreference = 'Stop'
[void][Reflection.Assembly]::LoadFrom($Cecil)
$op = [Mono.Cecil.Cil.OpCodes]
$count = [ordered]@{ port = 0; loopback = 0; playhead = 0; buttons = 0; explorer = 0; vsync = 0; jacket = 0; wait = 0 }

function Open-Module([string]$path) {
    $resolver = New-Object Mono.Cecil.DefaultAssemblyResolver
    $resolver.AddSearchDirectory($Managed)
    $options = New-Object Mono.Cecil.ReaderParameters
    $options.AssemblyResolver = $resolver
    $options.InMemory = $true
    [Mono.Cecil.ModuleDefinition]::ReadModule($path, $options)
}
function New-Helper($type, [string]$name, $returns, $parameters) {
    $method = New-Object Mono.Cecil.MethodDefinition($name, [Mono.Cecil.MethodAttributes]'Assembly,Static,HideBySig', $returns)
    foreach ($p in $parameters) { $method.Parameters.Add((New-Object Mono.Cecil.ParameterDefinition($p))) }
    $type.Methods.Add($method)
    $method
}
function Add-Code($method, $instructions) {
    $il = $method.Body.GetILProcessor()
    foreach ($i in $instructions) { $il.Append($i) }
}

# --- the viewer itself
$file = Join-Path $Managed 'Assembly-CSharp.dll'
$module = Open-Module $file
$play = $module.GetTypes() | Where-Object Name -eq 'PlayManager' | Select-Object -First 1
$safe = $null
foreach ($type in @($module.GetTypes())) {
    foreach ($method in @($type.Methods)) {
        if (-not $method.HasBody) { continue }
        $code = $method.Body.Instructions
        for ($i = 0; $i -lt $code.Count; $i++) {
            $x = $code[$i]
            if ($x.OpCode.Name -eq 'ldc.i4' -and $x.Operand -eq 8083) { $x.Operand = $Port; $count.port++ }
            elseif ($type.Name -eq 'WsServer' -and $x.OpCode.Name -eq 'ldsfld' -and $x.Operand.Name -eq 'Any' -and $x.Operand.DeclaringType.Name -eq 'IPAddress') {
                # Local connections are enough, and this avoids a Windows firewall prompt.
                $x.Operand = New-Object Mono.Cecil.FieldReference('Loopback', $x.Operand.FieldType, $x.Operand.DeclaringType)
                $count.loopback++
            }
            elseif ($x.OpCode.Name -eq 'ldstr' -and $x.Operand -eq 'majdata_playhead') { $x.Operand = "majdata_playhead_$Port"; $count.playhead++ }
            elseif ($x.OpCode.Name -eq 'ldfld' -and $x.Operand.Name -match '^_?canvasButtons$' -and "$($code[$i + 2].Operand)" -match 'GameObject::SetActive') {
                # Record mode hides this object, but 6.3.0 no longer has it: skip the call when it is missing.
                $call = $code[$i + 2]
                if ($null -eq $safe) {
                    $go = $call.Operand.DeclaringType
                    $object = New-Object Mono.Cecil.TypeReference('UnityEngine', 'Object', $module, $go.Scope)
                    $exists = New-Object Mono.Cecil.MethodReference('op_Implicit', $module.TypeSystem.Boolean, $object)
                    $exists.Parameters.Add((New-Object Mono.Cecil.ParameterDefinition($object)))
                    $safe = New-Helper $play 'SetActiveIfPresent' $module.TypeSystem.Void @($go, $module.TypeSystem.Boolean)
                    $il = $safe.Body.GetILProcessor()
                    $end = $il.Create($op::Ret)
                    Add-Code $safe @($il.Create($op::Ldarg_0), $il.Create($op::Call, $exists), $il.Create($op::Brfalse, $end),
                        $il.Create($op::Ldarg_0), $il.Create($op::Ldarg_1), $il.Create($op::Callvirt, $call.Operand), $end)
                }
                $call.OpCode = $op::Call
                $call.Operand = $safe
                $count.buttons++
            }
            elseif ($i -gt 0 -and $type.FullName -match 'ScreenRecorder' -and "$($x.Operand)" -match 'QualitySettings::set_vSyncCount' -and $code[$i - 1].OpCode.Name -eq 'ldc.i4.0') {
                # Unthrottled rendering outruns the encoder and the background video.
                $code[$i - 1].OpCode = $op::Ldc_I4
                $code[$i - 1].Operand = $VSync
                $count.vsync++
            }
        }
        if ($type.Name -eq 'ScreenRecorder' -and $method.Name -eq 'OpenFileLocation') {
            $method.Body.GetILProcessor().InsertBefore($code[0], [Mono.Cecil.Cil.Instruction]::Create($op::Ret))
            $count.explorer++
        }
    }
}
# With a background video the intro card never gets its jacket: set it when the card starts.
$bg = $module.GetTypes() | Where-Object Name -eq 'BgManager' | Select-Object -First 1
$image = $bg.Fields | Where-Object Name -eq '_jacketImage'
$cover = $bg.Fields | Where-Object Name -eq '_cover'
$card = $bg.Methods | Where-Object Name -eq 'PlaySongDetail'
$show = $bg.Methods | Where-Object Name -eq 'ShowCover'
if ($image -and $cover -and $card -and $show) {
    $get = $show.Body.Instructions | Where-Object { "$($_.Operand)" -match 'Sprite::get_texture' } | Select-Object -First 1
    $set = $show.Body.Instructions | Where-Object { "$($_.Operand)" -match 'RawImage::set_texture' } | Select-Object -First 1
    if ($get -and $set) {
        $il = $card.Body.GetILProcessor()
        $start = $card.Body.Instructions[0]
        foreach ($i in @($il.Create($op::Ldarg_0), $il.Create($op::Ldfld, $cover), $il.Create($op::Brfalse, $start),
                $il.Create($op::Ldarg_0), $il.Create($op::Ldfld, $image), $il.Create($op::Ldarg_0), $il.Create($op::Ldfld, $cover),
                $il.Create($op::Callvirt, $get.Operand), $il.Create($op::Callvirt, $set.Operand))) { $il.InsertBefore($start, $i) }
        $count.jacket++
    }
}
$module.Write($file)

# --- the recorder: wait for a free capture buffer instead of dropping the frame
foreach ($path in @(Get-ChildItem $Managed -Filter 'MajdataPlay.FFmpeg*.dll' | ForEach-Object FullName)) {
    $module = Open-Module $path
    $type = $module.GetTypes() | Where-Object Name -eq 'FFmpegCameraCapturer' | Select-Object -First 1
    if ($null -eq $type) { continue }
    $calls = @($type.Methods | Where-Object HasBody | ForEach-Object { $_.Body.Instructions } |
        Where-Object { $_.OpCode.Name -like 'call*' -and $_.Operand.Name -eq 'TryReserve' })
    $request = $module.GetTypeReferences() | Where-Object Name -eq 'AsyncGPUReadbackRequest' | Select-Object -First 1
    $thread = $module.GetTypeReferences() | Where-Object FullName -eq 'System.Threading.Thread' | Select-Object -First 1
    if ($calls.Count -ne 1 -or $null -eq $request -or $null -eq $thread) { continue }
    $try = $calls[0].Operand
    if ($try.Parameters.Count -ne 2) { continue }
    $void = $module.TypeSystem.Void
    $readback = New-Object Mono.Cecil.TypeReference('UnityEngine.Rendering', 'AsyncGPUReadback', $module, $request.Scope)
    $flush = New-Object Mono.Cecil.MethodReference('WaitAllRequests', $void, $readback)
    $sleep = New-Object Mono.Cecil.MethodReference('Sleep', $void, $thread)
    $sleep.Parameters.Add((New-Object Mono.Cecil.ParameterDefinition($module.TypeSystem.Int32)))
    $wait = New-Helper $type 'WaitReserve' $try.ReturnType (@($try.DeclaringType) + @($try.Parameters | ForEach-Object ParameterType))
    $wait.Body.InitLocals = $true
    $wait.Body.Variables.Add((New-Object Mono.Cecil.Cil.VariableDefinition($module.TypeSystem.Int32)))
    $wait.Body.Variables.Add((New-Object Mono.Cecil.Cil.VariableDefinition($try.ReturnType)))
    $il = $wait.Body.GetILProcessor()
    $again = $il.Create($op::Ldarg_0)
    $busy = $il.Create($op::Call, $flush)
    Add-Code $wait @($again, $il.Create($op::Ldarg_1), $il.Create($op::Ldarg_2), $il.Create($op::Callvirt, $try), $il.Create($op::Stloc_1),
        $il.Create($op::Ldloc_1), $il.Create($op::Brfalse, $busy), $il.Create($op::Ldloc_1), $il.Create($op::Ret),
        $busy, $il.Create($op::Ldc_I4_1), $il.Create($op::Call, $sleep),
        $il.Create($op::Ldloc_0), $il.Create($op::Ldc_I4_1), $il.Create($op::Add), $il.Create($op::Stloc_0),
        $il.Create($op::Ldloc_0), $il.Create($op::Ldc_I4, 5000), $il.Create($op::Blt, $again),
        $il.Create($op::Ldnull), $il.Create($op::Ret))
    $calls[0].OpCode = $op::Call
    $calls[0].Operand = $wait
    $module.Write($path)
    $count.wait++
}
($count.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join ' '
if ($count.port -ne 1) { throw "expected one server port, found $($count.port)" }
