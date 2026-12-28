# Submodule changes waiting for branches of their own

The 2026-12-28 maintenance also changes four submodules, whose commits
belong in their own repositories. Until they are there, each change is a
patch on the commit this repository points at:

```
for m in adventure-tools avatar-stations locomotion wirenook-assets; do
  git -C modules/$m apply "$PWD/docs/submodule-patches/$m.patch"
done
```

Delete this folder once the submodules are committed and the pointers
moved. Without the patches, the portals do not let go, the avatar still
begins undrawn (and `verify` says so), and sitting is still too high.
