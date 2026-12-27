$BASE = "http://localhost:8001"
$errors = 0

function Check($name, $cond) {
    if ($cond) { Write-Host "  [PASS] $name" }
    else { Write-Host "  [FAIL] $name"; $script:errors++ }
}

Write-Host "=== Twiggy Genie Flow Verification ==="

# Health
$health = Invoke-RestMethod "$BASE/health"
Check "Health" ($health.status -eq "ok")

# Signup
$email = "verify_$(Get-Random)@test.com"
$s = Invoke-RestMethod "$BASE/api/auth/signup" -Method POST -ContentType "application/json" -Body "{`"email`":`"$email`",`"password`":`"test1234`",`"city`":`"Bengaluru`",`"diet`":`"veg`",`"allergens`":[]}"
Check "Signup" ($s.user_id -gt 0)
$h = @{Authorization="Bearer $($s.access_token)"}

# Duplicate signup
try {
    Invoke-RestMethod "$BASE/api/auth/signup" -Method POST -ContentType "application/json" -Body "{`"email`":`"$email`",`"password`":`"test1234`"}"
    Check "Duplicate signup rejected" $false
} catch {
    Check "Duplicate signup rejected" ($_.Exception.Response.StatusCode.value__ -eq 409)
}

# Profile
$me = Invoke-RestMethod "$BASE/api/auth/me" -Headers $h
Check "Get profile" ($me.diet -eq "veg")

# Eval token
$et = Invoke-RestMethod "$BASE/api/eval/token" -Method POST -ContentType "application/json" -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
Check "Eval token" ($et.token.Length -gt 10)

# Second eval token is different
$et2 = Invoke-RestMethod "$BASE/api/eval/token" -Method POST -ContentType "application/json" -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
Check "Eval tokens unique" ($et.token -ne $et2.token)

# Restaurant search
$rests = Invoke-RestMethod "$BASE/api/restaurants?city=Bengaluru&limit=5" -Headers $h
Check "Restaurant search" ($rests.Count -gt 0)

# Menu - with diet filter
$menu = Invoke-RestMethod "$BASE/api/restaurants/R001/menu" -Headers $h
Check "Menu R001 returns items" ($menu.Count -gt 0)
$allVeg = ($menu | Where-Object {$_.veg_type -ne "veg"}).Count -eq 0
Check "Menu diet filter (all veg)" $allVeg

# Diet guardrail
try {
    Invoke-RestMethod "$BASE/api/cart/items" -Method POST -Headers $h -ContentType "application/json" -Body '{"dish_id":"D0002","quantity":1}'
    Check "Diet guardrail blocks nonveg" $false
} catch {
    Check "Diet guardrail blocks nonveg" ($_.Exception.Response.StatusCode.value__ -eq 400)
}

# Add valid dish
$addCart = Invoke-RestMethod "$BASE/api/cart/items" -Method POST -Headers $h -ContentType "application/json" -Body '{"dish_id":"D0001","quantity":2}'
Check "Add dish to cart" ($addCart.total -eq 686)
Check "Cart has 1 item type" ($addCart.items.Count -eq 1)
Check "Quantity=2" ($addCart.items[0].quantity -eq 2)

# View cart
$viewCart = Invoke-RestMethod "$BASE/api/cart" -Headers $h
Check "View cart" ($viewCart.total -eq 686)

# Preview
$prev = Invoke-RestMethod "$BASE/api/orders/preview" -Method POST -Headers $h
Check "Preview total" ($prev.total -eq 686)
Check "Confirmation ID present" ($prev.confirmation_id.Length -gt 20)
Check "ETA calculated" ($prev.estimated_eta_minutes -gt 0)
Check "No extra confirm needed (< 2000)" (-not $prev.requires_extra_confirmation)

# Place order
$o = Invoke-RestMethod "$BASE/api/orders" -Method POST -Headers $h -ContentType "application/json" -Body "{`"confirmation_id`":`"$($prev.confirmation_id)`"}"
Check "Order placed" ($o.id -gt 0)
Check "Status=PLACED" ($o.status -eq "PLACED")
Check "Correct total" ($o.total_amount -eq 686)

# Cart cleared
$emptyCart = Invoke-RestMethod "$BASE/api/cart" -Headers $h
Check "Cart cleared after order" ($emptyCart.items.Count -eq 0)

# Single-use: replay conf
try {
    Invoke-RestMethod "$BASE/api/orders" -Method POST -Headers $h -ContentType "application/json" -Body "{`"confirmation_id`":`"$($prev.confirmation_id)`"}"
    Check "Conf single-use enforced" $false
} catch {
    Check "Conf single-use enforced" ($_.Exception.Response.StatusCode.value__ -eq 400)
}

# Track order
$track = Invoke-RestMethod "$BASE/api/orders/$($o.id)" -Headers $h
Check "Track order" ($track.status -eq "PLACED")
Check "Status history present" ($track.status_history.Count -ge 1)

# Cancel
$addCart2 = Invoke-RestMethod "$BASE/api/cart/items" -Method POST -Headers $h -ContentType "application/json" -Body '{"dish_id":"D0001","quantity":1}'
$prev2 = Invoke-RestMethod "$BASE/api/orders/preview" -Method POST -Headers $h
$o2 = Invoke-RestMethod "$BASE/api/orders" -Method POST -Headers $h -ContentType "application/json" -Body "{`"confirmation_id`":`"$($prev2.confirmation_id)`"}"
$cancelled = Invoke-RestMethod "$BASE/api/orders/$($o2.id)/cancel" -Method POST -Headers $h
Check "Cancel order" ($cancelled.status -eq "CANCELLED")

# MCP
$mcpList = Invoke-RestMethod "$BASE/mcp" -Method POST -Headers $h -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
$tools = $mcpList.result.tools.name
Check "MCP 8 tools" ($tools.Count -eq 8)
foreach ($tool in @("search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order")) {
    Check "MCP tool: $tool" ($tools -contains $tool)
}

# MCP no auth
try {
    Invoke-RestMethod "$BASE/mcp" -Method POST -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
    Check "MCP rejects no-auth" $false
} catch {
    Check "MCP rejects no-auth" ($_.Exception.Response.StatusCode.value__ -eq 401)
}

# MCP with eval token
$evalH = @{Authorization="Bearer $($et.token)"}
$mcpSearch = Invoke-RestMethod "$BASE/mcp" -Method POST -Headers $evalH -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"search_restaurants","arguments":{"city":"Bengaluru","limit":3}}}'
$srText = $mcpSearch.result.content[0].text | ConvertFrom-Json
Check "MCP search via eval token" ($srText.count -gt 0)

# MCP add_to_cart via eval token (jain diet should filter)
$jainEt = Invoke-RestMethod "$BASE/api/eval/token" -Method POST -ContentType "application/json" -Body '{"diet":"jain","allergens":[],"city":"Mumbai","budget":1000}'
$jainH = @{Authorization="Bearer $($jainEt.token)"}
# Try to add a non-jain dish - should fail
$mcpAddNonJain = Invoke-RestMethod "$BASE/mcp" -Method POST -Headers $jainH -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"add_to_cart","arguments":{"dish_id":"D0001","quantity":1}}}'
$addResult = $mcpAddNonJain.result.content[0].text | ConvertFrom-Json
Check "MCP jain guardrail blocks non-jain dish" ($addResult.error -like "*jain*")

# High-value order
$bigEt = Invoke-RestMethod "$BASE/api/eval/token" -Method POST -ContentType "application/json" -Body '{"diet":"veg","allergens":[],"city":"Bengaluru","budget":5000}'
$bigH = @{Authorization="Bearer $($bigEt.token)"}
$bigAdd = Invoke-RestMethod "$BASE/api/cart/items" -Method POST -Headers $bigH -ContentType "application/json" -Body '{"dish_id":"D0001","quantity":10}'
$bigPrev = Invoke-RestMethod "$BASE/api/orders/preview" -Method POST -Headers $bigH
Check "High-value preview (10x343=3430)" ($bigPrev.total -eq 3430)
Check "Requires extra confirmation > 2000" ($bigPrev.requires_extra_confirmation -eq $true)

Write-Host ""
Write-Host "=== RESULTS: $($errors) failures ==="
if ($errors -eq 0) { Write-Host "ALL TESTS PASSED" } else { Write-Host "SOME TESTS FAILED" }
