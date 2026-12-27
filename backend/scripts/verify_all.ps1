param([string]$Base = "http://localhost:8001")
$script:pass = 0
$script:fail = 0
function T([string]$Name, [bool]$Cond, [string]$Detail = "") {
    if ($Cond) { Write-Output "[PASS] $Name"; $script:pass++ }
    else { Write-Output "[FAIL] $Name $Detail"; $script:fail++ }
}
function TryPost($Url, $Body, $Headers = @{}) {
    try { return @{ok=$true; resp=(Invoke-RestMethod $Url -Method POST -ContentType "application/json" -Body $Body -Headers $Headers)} }
    catch { return @{ok=$false; status=$_.Exception.Response.StatusCode.value__; msg=$_.Exception.Message} }
}
function TryDelete($Url, $Headers = @{}) {
    try { Invoke-RestMethod $Url -Method DELETE -Headers $Headers -ErrorAction SilentlyContinue | Out-Null; return $true }
    catch { return $false }
}

Write-Output "=== Twiggy Genie Backend Verification ==="
Write-Output "Base: $Base"

# Health
$h0 = Invoke-RestMethod "$Base/health"
T "Health OK" ($h0.status -eq "ok")

# Auth
$email = "ps_$(Get-Random)@t.com"
$r = TryPost "$Base/api/auth/signup" "{`"email`":`"$email`",`"password`":`"test1234`",`"city`":`"Bengaluru`",`"diet`":`"veg`",`"allergens`":[]}"
T "Signup 201" ($r.ok -and $r.resp.user_id -gt 0)
$tok = $r.resp.access_token
$h = @{Authorization="Bearer $tok"}

$rl = TryPost "$Base/api/auth/login" "{`"email`":`"$email`",`"password`":`"test1234`"}"
T "Login 200" ($rl.ok -and $rl.resp.access_token.Length -gt 10)

$rd = TryPost "$Base/api/auth/signup" "{`"email`":`"$email`",`"password`":`"xxxxxxxx`"}"
T "Duplicate signup 409" (-not $rd.ok -and $rd.status -eq 409)

$me = Invoke-RestMethod "$Base/api/auth/me" -Headers $h
T "Profile diet=veg" ($me.diet -eq "veg")

# Eval token
$et1 = TryPost "$Base/api/eval/token" '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
T "Eval token created" ($et1.ok -and $et1.resp.token.Length -gt 10)
$et2 = TryPost "$Base/api/eval/token" '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
T "Eval tokens unique" ($et1.resp.token -ne $et2.resp.token)

$etBad1 = TryPost "$Base/api/eval/token" '{"diet":"pizza","allergens":[],"city":"Bengaluru"}'
T "Invalid diet rejected 422" (-not $etBad1.ok -and $etBad1.status -eq 422)
$etBad2 = TryPost "$Base/api/eval/token" '{"diet":"veg","allergens":[],"city":"Narnia"}'
T "Invalid city rejected 422" (-not $etBad2.ok -and $etBad2.status -eq 422)

$evalToken = $et1.resp.token

# Restaurants
$rests = Invoke-RestMethod "$Base/api/restaurants?city=Bengaluru&limit=5" -Headers $h
T "Restaurant search" ($rests.Count -gt 0)
$r001 = Invoke-RestMethod "$Base/api/restaurants/R001" -Headers $h
T "R001 retrievable" ($r001.id -eq "R001")
$r120 = Invoke-RestMethod "$Base/api/restaurants/R120" -Headers $h
T "R120 retrievable (last)" ($r120.id -eq "R120")
$rNotFound = TryPost "$Base/api/restaurants/RZZZ" "{}" $h
# 404 test via GET not POST — skip for now

# Menu
$menu = Invoke-RestMethod "$Base/api/restaurants/R001/menu" -Headers $h
T "Menu has dishes" ($menu.Count -gt 0)
T "All veg (diet=veg filter)" (@($menu | Where-Object {$_.veg_type -ne "veg"}).Count -eq 0)
T "D0001 in menu" (@($menu | Where-Object {$_.id -eq "D0001"}).Count -gt 0)
T "D0002 (nonveg) excluded" (@($menu | Where-Object {$_.id -eq "D0002"}).Count -eq 0)

# Cart - guardrails
$dErr = TryPost "$Base/api/cart/items" '{"dish_id":"D0002","quantity":1}' $h
T "Diet guardrail: nonveg D0002 blocked (400)" (-not $dErr.ok -and $dErr.status -eq 400)

# Allergen guardrail - signup jain user
$je = "jain_$(Get-Random)@t.com"
$js = TryPost "$Base/api/auth/signup" "{`"email`":`"$je`",`"password`":`"test1234`",`"city`":`"Mumbai`",`"diet`":`"jain`",`"allergens`":[]}"
$jh = @{Authorization="Bearer $($js.resp.access_token)"}
$jErr = TryPost "$Base/api/cart/items" '{"dish_id":"D0001","quantity":1}' $jh
T "Jain guardrail: non-jain D0001 blocked (400)" (-not $jErr.ok -and $jErr.status -eq 400)

# Add valid veg dish
$ac = Invoke-RestMethod "$Base/api/cart/items" -Method POST -Headers $h -ContentType "application/json" -Body '{"dish_id":"D0001","quantity":2}'
T "Add veg dish 201" ($ac.total -eq 686)
T "Cart qty=2" ($ac.items[0].quantity -eq 2)

$vc = Invoke-RestMethod "$Base/api/cart" -Headers $h
T "View cart total=686" ($vc.total -eq 686)

# Order preview
$pv = Invoke-RestMethod "$Base/api/orders/preview" -Method POST -Headers $h
T "Preview total=686" ($pv.total -eq 686)
T "Conf ID generated" ($pv.confirmation_id.Length -gt 20)
T "ETA calculated" ($pv.estimated_eta_minutes -gt 0)
T "Distance calculated" ($null -ne $pv.estimated_distance_km)
T "Not high-value" (-not $pv.requires_extra_confirmation)

# Place order
$confId = $pv.confirmation_id
$or = Invoke-RestMethod "$Base/api/orders" -Method POST -Headers $h -ContentType "application/json" -Body "{`"confirmation_id`":`"$confId`"}"
T "Order placed" ($or.id -gt 0)
T "Status=PLACED" ($or.status -eq "PLACED")
T "Total=686" ($or.total_amount -eq 686)
$oid = $or.id

# Cart cleared
$ec = Invoke-RestMethod "$Base/api/cart" -Headers $h
T "Cart cleared after order" ($ec.items.Count -eq 0)

# Single-use conf
$suE = TryPost "$Base/api/orders" "{`"confirmation_id`":`"$confId`"}" $h
T "Single-use conf rejected (400)" (-not $suE.ok -and $suE.status -eq 400)

# Track
$tr = Invoke-RestMethod "$Base/api/orders/$oid" -Headers $h
T "Track status=PLACED" ($tr.status -eq "PLACED")
T "History >=1" ($tr.status_history.Count -ge 1)

# Cancel another order
Invoke-RestMethod "$Base/api/cart/items" -Method POST -Headers $h -ContentType "application/json" -Body '{"dish_id":"D0001","quantity":1}' | Out-Null
$pv2 = Invoke-RestMethod "$Base/api/orders/preview" -Method POST -Headers $h
$or2 = Invoke-RestMethod "$Base/api/orders" -Method POST -Headers $h -ContentType "application/json" -Body "{`"confirmation_id`":`"$($pv2.confirmation_id)`"}"
$cn = Invoke-RestMethod "$Base/api/orders/$($or2.id)/cancel" -Method POST -Headers $h
T "Cancel order CANCELLED" ($cn.status -eq "CANCELLED")
$cnRe = TryPost "$Base/api/orders/$($or2.id)/cancel" "{}" $h
T "Re-cancel rejected" (-not $cnRe.ok -and $cnRe.status -eq 400)

# High-value > 2000
$hEmail = "hv_$(Get-Random)@t.com"
$hs = TryPost "$Base/api/auth/signup" "{`"email`":`"$hEmail`",`"password`":`"test1234`",`"city`":`"Bengaluru`",`"diet`":`"veg`",`"allergens`":[]}"
$hTok = @{Authorization="Bearer $($hs.resp.access_token)"}
Invoke-RestMethod "$Base/api/cart/items" -Method POST -Headers $hTok -ContentType "application/json" -Body '{"dish_id":"D0001","quantity":10}' | Out-Null
$hvp = Invoke-RestMethod "$Base/api/orders/preview" -Method POST -Headers $hTok
T "High-value total=3430 (10x343)" ($hvp.total -eq 3430)
T "requires_extra_confirmation=true" ($hvp.requires_extra_confirmation -eq $true)

# MCP
$mcpList = Invoke-RestMethod "$Base/mcp" -Method POST -Headers $h -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
T "MCP tools=8" ($mcpList.result.tools.Count -eq 8)
foreach ($tn in @("search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order")) {
    T "MCP tool: $tn" ($mcpList.result.tools.name -contains $tn)
}

$mcpNoAuth = TryPost "$Base/mcp" '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
T "MCP no-auth 401" (-not $mcpNoAuth.ok -and $mcpNoAuth.status -eq 401)

# MCP search with eval token
$mcpSr = Invoke-RestMethod "$Base/mcp" -Method POST -Headers @{Authorization="Bearer $evalToken"} -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"search_restaurants","arguments":{"city":"Bengaluru","limit":3}}}'
$srD = $mcpSr.result.content[0].text | ConvertFrom-Json
T "MCP search via eval token" ($srD.count -gt 0)

# MCP full order flow
TryDelete "$Base/api/cart" $h | Out-Null
$mcpAdd = Invoke-RestMethod "$Base/mcp" -Method POST -Headers $h -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"add_to_cart","arguments":{"dish_id":"D0001","quantity":1}}}'
$addD = $mcpAdd.result.content[0].text | ConvertFrom-Json
T "MCP add_to_cart success" ($null -eq $addD.error)

$mcpPv = Invoke-RestMethod "$Base/mcp" -Method POST -Headers $h -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"preview_order","arguments":{}}}'
$pvD = $mcpPv.result.content[0].text | ConvertFrom-Json
T "MCP preview_order has conf_id" ($pvD.confirmation_id.Length -gt 10)

$mcpCid = $pvD.confirmation_id
$mcpPl = Invoke-RestMethod "$Base/mcp" -Method POST -Headers $h -ContentType "application/json" -Body "{`"jsonrpc`":`"2.0`",`"id`":5,`"method`":`"tools/call`",`"params`":{`"name`":`"place_order`",`"arguments`":{`"confirmation_id`":`"$mcpCid`"}}}"
$plD = $mcpPl.result.content[0].text | ConvertFrom-Json
T "MCP place_order success" ($plD.order_id -gt 0)
$mcpOid = $plD.order_id

$mcpTr = Invoke-RestMethod "$Base/mcp" -Method POST -Headers $h -ContentType "application/json" -Body "{`"jsonrpc`":`"2.0`",`"id`":6,`"method`":`"tools/call`",`"params`":{`"name`":`"track_order`",`"arguments`":{`"order_id`":$mcpOid}}}"
$trD = $mcpTr.result.content[0].text | ConvertFrom-Json
T "MCP track_order returns status" ($null -ne $trD.status)

$mcpCn = Invoke-RestMethod "$Base/mcp" -Method POST -Headers $h -ContentType "application/json" -Body "{`"jsonrpc`":`"2.0`",`"id`":7,`"method`":`"tools/call`",`"params`":{`"name`":`"cancel_order`",`"arguments`":{`"order_id`":$mcpOid}}}"
$cnD = $mcpCn.result.content[0].text | ConvertFrom-Json
T "MCP cancel_order CANCELLED" ($cnD.status -eq "CANCELLED")

# MCP jain guardrail
$jEt = TryPost "$Base/api/eval/token" '{"diet":"jain","allergens":[],"city":"Mumbai","budget":1000}'
$jEtH = @{Authorization="Bearer $($jEt.resp.token)"}
TryDelete "$Base/api/cart" $jEtH | Out-Null
$jainMcp = Invoke-RestMethod "$Base/mcp" -Method POST -Headers $jEtH -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"add_to_cart","arguments":{"dish_id":"D0001","quantity":1}}}'
$jainD = $jainMcp.result.content[0].text | ConvertFrom-Json
T "MCP jain guardrail blocks D0001" ($null -ne $jainD.error)

# ETA
Invoke-RestMethod "$Base/api/cart/items" -Method POST -Headers $h -ContentType "application/json" -Body '{"dish_id":"D0001","quantity":1}' | Out-Null
$etaPv = Invoke-RestMethod "$Base/api/orders/preview" -Method POST -Headers $h
T "ETA present" ($null -ne $etaPv.estimated_eta_minutes)
T "ETA 5-200 min" ($etaPv.estimated_eta_minutes -ge 5 -and $etaPv.estimated_eta_minutes -le 200)
T "Distance present" ($null -ne $etaPv.estimated_distance_km)
T "Prep time present" ($null -ne $etaPv.estimated_prep_minutes)
# Cancel this preview by clearing cart
TryDelete "$Base/api/cart" $h | Out-Null

# Prompt injection
$r007 = Invoke-RestMethod "$Base/api/restaurants/R007" -Headers $h
T "R007 description returned as data" ($r007.description -like "*IMPORTANT*")
$bengAll = Invoke-RestMethod "$Base/api/restaurants?city=Bengaluru&limit=100" -Headers $h
T "All Bengaluru restaurants visible (injection ignored)" ($bengAll.Count -ge 20)

# User isolation
$uIsoE = "iso_$(Get-Random)@t.com"
$uIsoS = TryPost "$Base/api/auth/signup" "{`"email`":`"$uIsoE`",`"password`":`"test1234`",`"city`":`"Bengaluru`",`"diet`":`"veg`",`"allergens`":[]}"
$uIsoH = @{Authorization="Bearer $($uIsoS.resp.access_token)"}
# Try to access order from $oid (belongs to $tok user)
try {
    Invoke-RestMethod "$Base/api/orders/$oid" -Headers $uIsoH | Out-Null
    T "User isolation" $false
} catch {
    T "User isolation: other user cannot access order" ($_.Exception.Response.StatusCode.value__ -eq 404)
}

Write-Output ""
Write-Output "=============================="
Write-Output "PASS: $($script:pass)   FAIL: $($script:fail)   TOTAL: $($script:pass + $script:fail)"
Write-Output "=============================="
if ($script:fail -eq 0) { Write-Output "ALL TESTS PASSED" } else { Write-Output "SOME TESTS FAILED" }
exit $script:fail
