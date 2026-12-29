import { beforeEach, describe, expect, it } from "vitest";
import { saveHome, storedHome } from "./homes.ts";

const TEST_AGENT = "npub1xunf43pukyqhp2lee67y9d77zgdxdccc85g42y659y27k6e9tkjs8q54v0";

beforeEach(() => {
  localStorage.clear();
});

describe("the selected home", () => {
  it("is remembered per browser, and a bad value is ignored", () => {
    expect(storedHome()).toBe("");
    saveHome(TEST_AGENT);
    expect(storedHome()).toBe(TEST_AGENT);
    saveHome("home-farm");
    expect(storedHome()).toBe("home-farm");
    saveHome("not a key");
    expect(storedHome()).toBe("");
  });
});
