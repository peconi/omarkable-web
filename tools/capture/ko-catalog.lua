-- tools/capture/ko-catalog.lua: for the web site's books-catalog scene only. tools/capture/scene.sh copies it into
-- KOReader's user patches for one start and removes it right after the picture. It opens the OPDS catalog and
-- Standard Ebooks in it, as the menu's Search > OPDS catalog and a tap on Standard Ebooks would: KOReader draws its
-- own touch UI, and a scripted run has no finger to open its menu.
local UIManager = require("ui/uimanager")

local tries = 0
local function open_catalog()
    tries = tries + 1
    local ok, FileManager = pcall(require, "apps/filemanager/filemanager")
    local fm = ok and FileManager.instance
    if not (fm and fm.opds) then
        if tries < 30 then UIManager:scheduleIn(1, open_catalog) end
        return
    end
    fm.opds:onShowOPDSCatalog()
    UIManager:scheduleIn(2, function()
        local browser = fm.opds.opds_browser
        if not browser then return end
        for _, item in ipairs(browser.item_table or {}) do
            if type(item.text) == "string" and item.text:find("Standard Ebooks", 1, true) then
                browser:onMenuSelect(item)
                return
            end
        end
    end)
end

UIManager:scheduleIn(2, open_catalog)
