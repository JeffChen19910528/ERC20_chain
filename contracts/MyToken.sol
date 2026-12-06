// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";

/// @notice Plain OpenZeppelin ERC20 plus a compare-and-set approve.
/// transferFrom needs no custom lock: the EVM executes transactions one at a
/// time and OpenZeppelin spends the allowance before moving the balance.
contract MyToken is ERC20 {
    error AllowanceChanged(uint256 actual, uint256 expected);

    constructor() ERC20("MyToken", "MTK") {
        _mint(msg.sender, 1000 * 10 ** decimals());
    }

    /// @notice Closes the real ERC20 allowance race: with plain `approve`, a
    /// spender can use the old allowance just before it is replaced and then
    /// use the new one too. This reverts if the allowance is not what the
    /// owner last saw.
    function approveIfUnchanged(address spender, uint256 expected, uint256 value) external returns (bool) {
        uint256 actual = allowance(msg.sender, spender);
        if (actual != expected) revert AllowanceChanged(actual, expected);
        return approve(spender, value);
    }
}
