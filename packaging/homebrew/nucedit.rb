# Homebrew cask for NucEdit — template.
#
# Use it once NucEdit has a GitHub Release with the .dmg files:
#   1. Create a repository called  homebrew-tap  on your GitHub account.
#   2. Copy this file to  Casks/nucedit.rb  in that repository.
#   3. Replace YOUR-USERNAME, and fill in the sha256 of each .dmg  (shasum -a 256 NucEdit-*.dmg).
#   4. Anyone (including you) can then install with:
#        brew install --cask YOUR-USERNAME/tap/nucedit
#      and update with  brew upgrade --cask nucedit
cask "nucedit" do
  arch arm: "arm64", intel: "x86_64"

  version "0.1.0"
  sha256 arm:   "REPLACE_WITH_SHA256_OF_ARM64_DMG",
         intel: "REPLACE_WITH_SHA256_OF_X86_64_DMG"

  url "https://github.com/YOUR-USERNAME/nucedit/releases/download/v#{version}/NucEdit-#{version}-macos-#{arch}.dmg"
  name "NucEdit"
  desc "Editor for Serpent, MCNP, OpenMC, SCALE and SOURCES-4C inputs and outputs"
  homepage "https://github.com/YOUR-USERNAME/nucedit"

  app "NucEdit.app"

  zap trash: [
    "~/Library/Preferences/com.nucedit.NucEdit.plist",
    "~/.cache/nucedit",
    "~/.nucedit",
  ]
end
